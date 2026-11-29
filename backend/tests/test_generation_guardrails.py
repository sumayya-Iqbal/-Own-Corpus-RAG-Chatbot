from app.generation.service import is_not_found_response


def test_detect_exact_not_found():
    assert is_not_found_response("NOT_FOUND") is True


def test_detect_not_found_with_explanation():
    assert is_not_found_response("The answer is unavailable.\n\nNOT_FOUND") is True


def test_detect_not_found_at_start():
    assert is_not_found_response("NOT_FOUND. No information available.") is True


def test_normal_answer_is_not_refusal():
    assert is_not_found_response("Employees receive annual leave.") is False
