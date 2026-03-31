from src.domain.models.task import TaskCreate, TaskGenerateRequest
from src.utils import build_result_filename


def test_build_result_filename_keeps_xianyu_compatibility():
    assert build_result_filename("MacBook Air", "xianyu") == "MacBook_Air_full_data.jsonl"


def test_build_result_filename_prefixes_non_default_platform():
    assert build_result_filename("iPhone 16 Pro", "jd") == "jd_iPhone_16_Pro_full_data.jsonl"


def test_task_create_accepts_jd_platform():
    task = TaskCreate(
        task_name="JD iPhone",
        platform="jd",
        keyword="iPhone 16 Pro",
        description="Monitor JD price changes",
        decision_mode="keyword",
        keyword_rules=["自营"],
    )
    assert task.platform == "jd"


def test_task_generate_request_defaults_to_xianyu():
    request = TaskGenerateRequest(
        task_name="Default Task",
        keyword="macbook",
        description="Need a MacBook",
        decision_mode="ai",
    )
    assert request.platform == "xianyu"
