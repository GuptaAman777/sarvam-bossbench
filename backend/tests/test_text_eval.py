from __future__ import annotations

from backend.analysis.text_eval import evaluate_roundtrip, normalize_text


def test_indic_digit_normalization():
    assert normalize_text("ट्रेन १२३०१ OTP ००४९१२") == "ट्रेन 12301 otp 004912"


def test_valid_tags_stripped_without_wer_penalty():
    res = evaluate_roundtrip(
        reference_text="<happy>You came back! [LAUGH] I knew you would.</happy>",
        transcript="You came back! I knew you would.",
    )
    assert res["wer"] == 0.0
    assert res["cer"] == 0.0
    assert res["leaked_tags"] == []


def test_unknown_tag_leak_detected():
    res = evaluate_roundtrip(
        reference_text="[YAWN] Wait, I am so tired.",
        transcript="yawn wait I am so tired",
    )
    assert "[YAWN]" in res["leaked_tags"]
    assert "P1_TAG_LEAKED_ALOUD" in res["flags"]


def test_entity_survival_with_comma_and_hyphen_tolerance():
    res = evaluate_roundtrip(
        reference_text="Bill ₹1,45,678.50, train 12301, phone 98765-43210, UPI aman.777@okaxis.",
        transcript="Bill 145678.50 train 12301 phone 9876543210 UPI aman.777@okaxis",
        invariants=["145678.50", "12301", "9876543210", "aman.777@okaxis"],
    )
    assert res["entity_survival_rate"] == 1.0
    assert res["missing_entities"] == []
    assert "P1_ENTITY_DROP" not in res["flags"]


def test_dropped_digit_flags_p1_entity_drop():
    res = evaluate_roundtrip(
        reference_text="Your OTP is 004912 and IFSC SBIN0001234.",
        transcript="Your OTP is 04912 and IFSC SBIN0001234.",
        invariants=["004912", "SBIN0001234"],
    )
    assert res["entity_survival_rate"] == 0.5
    assert "004912" in res["missing_entities"]
    assert "P1_ENTITY_DROP" in res["flags"]
    assert any(tok["op"] == "replace" for tok in res["word_diff"])


def test_hinglish_script_mismatch_detected():
    res = evaluate_roundtrip(
        reference_text="आपका order confirm हो गया है।",
        transcript="aapka order confirm ho gaya hai",
    )
    assert res["script_mismatch"] is True
    assert "WARN_SCRIPT_MISMATCH" in res["flags"]


def test_spoken_time_and_trailing_zero_equivalence():
    res = evaluate_roundtrip(
        reference_text="Train 12301 at 17:45, total ₹1,45,678.50.",
        transcript="Train 12301 at 5:45, total ₹1,45,678.5.",
        invariants=["12301", "17:45", "145678.50"],
    )
    assert res["entity_survival_rate"] == 1.0
    assert res["missing_entities"] == []
    assert "17:45 (12h_time)" in res["normalized_matches"]
    assert "145678.50 (trailing_zero)" in res["normalized_matches"]
    assert "P1_ENTITY_DROP" not in res["flags"]


def test_llm_ssml_stripper_preserves_valid_pro_tags():
    from backend.adapters.sarvam_llm import _clean_output

    raw = '<speak><happy>Hello!</happy> <break time="300ms"/> <lang>hi-IN</lang> <python>x=1</python> [LAUGH]</speak>'
    cleaned = _clean_output(raw, strip_ssml=True)
    assert "<happy>" in cleaned
    assert "</happy>" in cleaned
    assert "[LAUGH]" in cleaned
    assert "<speak>" not in cleaned
    assert "<break" not in cleaned
    assert "<lang>" not in cleaned
    assert "<python>" not in cleaned


def test_verbatim_spoken_words_match_entities_while_still_catching_ifsc_typo():
    # b4_t3 verbatim transcript
    r1 = evaluate_roundtrip(
        reference_text="Backup code 009184 expires at 11:30 PM at Gate 7B.",
        transcript="Backup code zero zero nine one eight four expires at eleven thirty P M at Gate seven B.",
        invariants=["009184", "11:30", "7B"],
    )
    assert r1["entity_survival_rate"] == 1.0
    assert r1["missing_entities"] == []

    # b2_t3: baseline SBIN0001234 matches, beta 'I F C S P I N' STILL caught as missing!
    r_base = evaluate_roundtrip(
        reference_text="IFSC SBIN0001234, OTP 004912, speed 85.5 km/h",
        transcript="I F S C S B I N zero zero zero one two three four O T P zero zero four nine one two speed eighty five point five",
        invariants=["SBIN0001234", "004912", "85.5"],
    )
    assert r_base["entity_survival_rate"] == 1.0

    r_beta = evaluate_roundtrip(
        reference_text="IFSC SBIN0001234, OTP 004912, speed 85.5 km/h",
        transcript="I F C S P I N zero zero zero one two three four O T P zero zero four nine one two speed eighty five point five",
        invariants=["SBIN0001234", "004912", "85.5"],
    )
    assert r_beta["missing_entities"] == ["SBIN0001234"]


def test_verbatim_english_cardinals_and_digit_runs():
    # Exact en-IN verbatim transcripts seen live in 11-Language Sweep
    r_words = evaluate_roundtrip(
        reference_text="Hello! Your order 4821 is confirmed. The total bill is ₹1,250 today.",
        transcript="Hello, your order four eight two one is confirmed. The total bill is one thousand two hundred and fifty rupees today.",
        invariants=["4821", "1250"],
    )
    assert r_words["entity_survival_rate"] == 1.0
    assert r_words["missing_entities"] == []
    assert "P1_ENTITY_DROP" not in r_words["flags"]

    r_lakh = evaluate_roundtrip(
        reference_text="Total ₹1,45,678 and OTP 004912 at ₹14,500",
        transcript="Total one lakh forty five thousand six hundred and seventy eight and OTP zero zero four nine one two at fourteen thousand five hundred",
        invariants=["145678", "004912", "14500"],
    )
    assert r_lakh["entity_survival_rate"] == 1.0
    assert r_lakh["missing_entities"] == []

    # Genuine wrong digit MUST still fail!
    r_wrong = evaluate_roundtrip(
        reference_text="Hello! Your order 4821 is confirmed.",
        transcript="Hello, your order four eight two nine is confirmed.",
        invariants=["4821"],
    )
    assert r_wrong["entity_survival_rate"] == 0.0
    assert r_wrong["missing_entities"] == ["4821"]
    assert "P1_ENTITY_DROP" in r_wrong["flags"]
