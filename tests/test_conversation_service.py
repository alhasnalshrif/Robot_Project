from volt.services.conversation_service import match_command, normalize_text


def test_normalizes_arabic_variants():
    assert normalize_text("أينَ المَعمَل؟") == "اين المعمل"


def test_finds_exact_and_fuzzy_commands():
    commands = [("أين معمل الاتصالات", "معمل الاتصالات في الدور الثاني")]
    assert match_command("اين معمل الاتصالات", commands).answer == commands[0][1]
    assert match_command("اين معمل الاتصال", commands, threshold=70).answer == commands[0][1]
