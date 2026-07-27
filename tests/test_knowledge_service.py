import pytest

from volt.knowledge.service import extract_text


def test_extract_text_reads_plain_text_and_rejects_unknown_format(tmp_path):
    text_file = tmp_path / 'guide.txt'
    text_file.write_text('Campus robotics guide', encoding='utf-8')
    assert extract_text(str(text_file)) == 'Campus robotics guide'
    with pytest.raises(ValueError):
        extract_text(str(tmp_path / 'unsupported.bin'))
