import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import quote_plus, urlparse, parse_qs

from playwright.async_api import TimeoutError as PlaywrightTimeoutError, async_playwright

from src.ai_handler import (
    cleanup_task_images,
    download_all_images,
    get_ai_analysis,
    send_ntfy_notification,
)
from src.config import RUN_HEADLESS
from src.keyword_rule_engine import build_search_text, evaluate_keyword_rules
from src.utils import (
    build_result_filename,
    get_link_unique_key,
    log_time,
    random_sleep,
    save_to_jsonl,
)


def _parse_price_value(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    cleaned = re.sub(r"[^0-9.]", "", str(value))
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _within_price_range(price_text: str, min_price, max_price) -> bool:
    current = _parse_price_value(price_text)
    if current is None:
        return False

    lower = _parse_price_value(min_price)
    upper = _parse_price_value(max_price)

    if lower is not None and current < lower:
        return False
    if upper is not None and current > upper:
        return False
    return True


def _normalize_jd_link(url: str) -> str:
    if not url:
        return ""
    if url.startswith("//"):
        return f"https:{url}"
    if url.startswith("/"):
        return f"https://item.jd.com{url}"
    return url


def _extract_jd_item_id(url: str) -> str:
    if not url:
        return ""
    match = re.search(r"/(\d+)\.html", url)
    if match:
        return match.group(1)
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    return (query.get("sku", [""]) or [""])[0]


def _build_output_path(keyword: str, platform: str) -> str:
    return os.path.join("jsonl", build_result_filename(keyword, platform))


def _load_cookie_payload(path: str) -> Optional[dict]:
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as file:
            payload = json.load(file)
    except Exception as exc:
        print(f"加载京东账号 Cookie 失败: {exc}")
        return None

    if isinstance(payload, list):
        return {"cookies": payload}
    if isinstance(payload, dict):
        if isinstance(payload.get("cookies"), list):
            return payload
        return {"cookies": [payload]} if payload.get("name") else None
    return None


def _normalize_cookie(cookie: dict) -> Optional[dict]:
    if not isinstance(cookie, dict):
        return None

    name = cookie.get("name")
    value = cookie.get("value")
    if not name or value is None:
        return None

    normalized = {
        "name": str(name),
        "value": str(value),
        "path": cookie.get("path") or "/",
        "httpOnly": bool(cookie.get("httpOnly", False)),
        "secure": bool(cookie.get("secure", False)),
        "sameSite": cookie.get("sameSite") or "Lax",
    }

    domain = cookie.get("domain")
    url = cookie.get("url")
    if domain:
        normalized["domain"] = str(domain)
    elif url:
        normalized["url"] = str(url)
    else:
        normalized["domain"] = ".jd.com"

    expires = cookie.get("expires")
    if expires not in (None, "", -1):
        try:
            normalized["expires"] = float(expires)
        except (TypeError, ValueError):
            pass

    return normalized


async def _apply_jd_account_state(context, account_state_file: Optional[str]) -> None:
    payload = _load_cookie_payload(account_state_file or "")
    if not payload:
        return

    cookies = [
        normalized
        for normalized in (_normalize_cookie(cookie) for cookie in payload.get("cookies", []))
        if normalized
    ]
    if not cookies:
        return

    await context.add_cookies(cookies)


def _load_price_history(keyword: str, platform: str) -> Dict[str, str]:
    history: Dict[str, str] = {}
    output_filename = _build_output_path(keyword, platform)
    if not os.path.exists(output_filename):
        return history

    try:
        with open(output_filename, "r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                product = record.get("商品信息", {})
                link = product.get("商品链接", "")
                price = str(product.get("当前售价", "")).strip()
                unique_key = get_link_unique_key(link)
                if unique_key and price:
                    history[unique_key] = price
    except Exception as exc:
        print(f"读取京东历史价格数据失败: {exc}")

    return history


async def _extract_search_items(page) -> List[dict]:
    return await page.evaluate(
        """() => {
            const items = Array.from(document.querySelectorAll('li.gl-item[data-sku]'));
            return items.map((item) => {
                const titleNode = item.querySelector('.p-name em');
                const title = titleNode ? titleNode.textContent.replace(/\\s+/g, ' ').trim() : '';
                const priceNode = item.querySelector('.p-price i') || item.querySelector('.p-price strong');
                const priceText = priceNode ? priceNode.textContent.replace(/\\s+/g, '').trim() : '';
                const linkNode = item.querySelector('.p-name a');
                const shopNode = item.querySelector('.p-shop a');
                const commentNode = item.querySelector('.p-commit a');
                const imgNode = item.querySelector('.p-img img');
                const rawImage = imgNode?.getAttribute('data-lazy-img') || imgNode?.getAttribute('source-data-lazy-img') || imgNode?.getAttribute('src') || '';
                return {
                    sku: item.getAttribute('data-sku') || '',
                    title,
                    price: priceText,
                    link: linkNode ? (linkNode.getAttribute('href') || '') : '',
                    shop: shopNode ? (shopNode.textContent || '').trim() : '',
                    comments: commentNode ? (commentNode.textContent || '').trim() : '',
                    image: rawImage,
                };
            }).filter((item) => item.sku && item.title && item.link);
        }"""
    )


async def _extract_detail_payload(page, item_data: dict) -> dict:
    image_urls = []
    try:
        image_urls = await page.evaluate(
            """() => Array.from(document.querySelectorAll('#spec-list img, .lh img'))
                .map((img) => img.getAttribute('src') || img.getAttribute('data-url') || img.getAttribute('data-lazy-img') || '')
                .filter(Boolean)
                .map((url) => url.startsWith('//') ? `https:${url}` : url)
            """
        )
    except Exception:
        image_urls = []

    if not image_urls and item_data.get("商品主图链接"):
        image_urls = [item_data["商品主图链接"]]

    detail = {
        "商品信息": item_data,
        "卖家信息": {
            "卖家名称": item_data.get("卖家名称", "未知"),
            "店铺名称": item_data.get("卖家名称", "未知"),
            "平台": "京东",
        },
    }
    detail["商品信息"]["商品图片列表"] = image_urls
    return detail


async def scrape_jd(task_config: dict, debug_limit: int = 0):
    keyword = task_config["keyword"]
    platform = "jd"
    account_state_file = task_config.get("account_state_file")
    max_pages = int(task_config.get("max_pages", 1) or 1)
    analyze_images = bool(task_config.get("analyze_images", True))
    decision_mode = str(task_config.get("decision_mode", "keyword")).strip().lower()
    if decision_mode not in {"ai", "keyword"}:
        decision_mode = "keyword"
    keyword_rules = task_config.get("keyword_rules") or []
    ai_prompt_text = task_config.get("ai_prompt_text", "")
    min_price = task_config.get("min_price")
    max_price = task_config.get("max_price")

    price_history = _load_price_history(keyword, platform)
    processed_item_count = 0

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=RUN_HEADLESS)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1440, "height": 960},
            locale="zh-CN",
        )
        await _apply_jd_account_state(context, account_state_file)
        page = await context.new_page()

        try:
            for page_num in range(1, max_pages + 1):
                if debug_limit and processed_item_count >= debug_limit:
                    break

                jd_page = page_num * 2 - 1
                url = (
                    f"https://search.jd.com/Search?keyword={quote_plus(keyword)}"
                    f"&enc=utf-8&page={jd_page}"
                )
                log_time(f"开始抓取京东搜索页: 第 {page_num} 页")
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_selector("li.gl-item[data-sku]", timeout=15000)
                await random_sleep(1, 2)

                raw_items = await _extract_search_items(page)
                if not raw_items:
                    log_time("当前页未抓取到商品，提前结束。")
                    break

                for raw_item in raw_items:
                    if debug_limit and processed_item_count >= debug_limit:
                        break

                    link = _normalize_jd_link(raw_item.get("link", ""))
                    item_id = raw_item.get("sku") or _extract_jd_item_id(link)
                    price_text = raw_item.get("price", "")
                    if not item_id or not link or not price_text:
                        continue
                    if not _within_price_range(price_text, min_price, max_price):
                        continue

                    image_url = _normalize_jd_link(raw_item.get("image", ""))
                    item_data = {
                        "商品标题": raw_item.get("title", ""),
                        "当前售价": f"¥{price_text.lstrip('¥')}",
                        "商品原价": raw_item.get("price", ""),
                        "浏览量": raw_item.get("comments", "N/A"),
                        "商品标签": ["京东"],
                        "发货地区": "京东",
                        "卖家名称": raw_item.get("shop", "") or "京东店铺",
                        "商品链接": link,
                        "发布时间": "未知",
                        "商品ID": item_id,
                        "商品主图链接": image_url,
                        "商品图片列表": [image_url] if image_url else [],
                    }

                    unique_key = get_link_unique_key(link)
                    previous_price = price_history.get(unique_key)
                    if previous_price == item_data["当前售价"]:
                        continue

                    detail_page = await context.new_page()
                    try:
                        await detail_page.goto(link, wait_until="domcontentloaded", timeout=30000)
                        await random_sleep(1, 2)
                    except PlaywrightTimeoutError:
                        await detail_page.close()
                        continue

                    try:
                        final_record = {
                            "抓取时间": datetime.now().isoformat(),
                            "搜索关键字": keyword,
                            "任务名称": task_config.get("task_name", keyword),
                            "平台": platform,
                        }
                        detail_payload = await _extract_detail_payload(detail_page, item_data)
                        final_record.update(detail_payload)

                        ai_analysis_result = None
                        downloaded_image_paths: List[str] = []

                        price_change_note = ""
                        if previous_price and previous_price != item_data["当前售价"]:
                            price_change_note = f"价格变化: {previous_price} -> {item_data['当前售价']}"
                            final_record["价格监控"] = {
                                "上次价格": previous_price,
                                "当前价格": item_data["当前售价"],
                                "发生变化": True,
                            }
                        elif previous_price is None:
                            final_record["价格监控"] = {
                                "上次价格": None,
                                "当前价格": item_data["当前售价"],
                                "发生变化": False,
                            }

                        if decision_mode == "keyword":
                            search_text = build_search_text(final_record)
                            ai_analysis_result = evaluate_keyword_rules(keyword_rules, search_text)
                            if price_change_note:
                                ai_analysis_result["reason"] = f"{ai_analysis_result['reason']}；{price_change_note}"
                        else:
                            if analyze_images:
                                downloaded_image_paths = await download_all_images(
                                    item_data["商品ID"],
                                    item_data.get("商品图片列表", []),
                                    task_config.get("task_name", "default"),
                                )

                            ai_analysis_result = await get_ai_analysis(
                                final_record,
                                downloaded_image_paths,
                                prompt_text=ai_prompt_text,
                            )
                            if not ai_analysis_result:
                                ai_analysis_result = {
                                    "analysis_source": "ai",
                                    "is_recommended": False,
                                    "reason": "AI analysis returned None after retries.",
                                    "keyword_hit_count": 0,
                                }
                            else:
                                ai_analysis_result.setdefault("analysis_source", "ai")
                                ai_analysis_result.setdefault("keyword_hit_count", 0)
                                if price_change_note:
                                    ai_analysis_result["reason"] = (
                                        f"{ai_analysis_result.get('reason', '')}；{price_change_note}".strip("；")
                                    )

                        final_record["ai_analysis"] = ai_analysis_result

                        if ai_analysis_result.get("is_recommended"):
                            await send_ntfy_notification(
                                item_data,
                                ai_analysis_result.get("reason", "京东价格监控命中"),
                            )

                        await save_to_jsonl(final_record, keyword, platform=platform)
                        price_history[unique_key] = item_data["当前售价"]
                        processed_item_count += 1
                    finally:
                        for img_path in downloaded_image_paths:
                            try:
                                if os.path.exists(img_path):
                                    os.remove(img_path)
                            except Exception:
                                pass
                        await detail_page.close()
                        await random_sleep(0.5, 1.5)

                await random_sleep(1, 2)
        finally:
            await context.close()
            await browser.close()
            cleanup_task_images(task_config.get("task_name", "default"))

    return processed_item_count
