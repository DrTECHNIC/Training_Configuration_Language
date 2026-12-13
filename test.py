import os
import tempfile

import pytest

from main import generate_toml, parse_custom_config


# Тестирование функции parse_custom_config
def test_parse_custom_config_valid():
    test_input = '''set name = @"Даниил" // Объявление имени пользователя
                    set age = 18 // Объявление возраста пользователя
                    set copy_name = ?[name] // Копирование имени
                    set features = { @"1", @"feature2", ?[copy_name], 19 }'''

    # Создаем временный файл для тестирования
    with tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8') as f:
        f.write(test_input)
        temp_file = f.name

    # Парсим файл
    config_data = parse_custom_config(temp_file)
    os.remove(temp_file)  # Удаляем временный файл после теста

    assert config_data is not None
    assert len(config_data) == 4  # Ожидаем 4 строки данных

    # Проверяем правильность парсинга
    assert config_data[0] == ('name', 'Даниил', 'Объявление имени пользователя')
    assert config_data[1] == ('age', 18, 'Объявление возраста пользователя')
    assert config_data[2] == ('copy_name', 'Даниил', 'Копирование имени')
    assert config_data[3] == ('features', ['1', 'feature2', 'Даниил', 19], None)


def test_parse_custom_config_invalid_syntax():
    test_input = '''set name = @"Даниил" // Объявление имени пользователя
                    set age = "invalid_value"'''  # Некорректное значение для "age"

    # Создаем временный файл для тестирования
    with tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8') as f:
        f.write(test_input)
        temp_file = f.name

    # Парсим файл
    config_data = parse_custom_config(temp_file)
    os.remove(temp_file)  # Удаляем временный файл после теста

    # Проверяем, что возникла ошибка и возвращается None
    assert config_data is None


def test_parse_custom_config_unknown_constant():
    test_input = '''set name = @"Даниил"
                    set copy_name = ?[Unknown_name]'''

    # Создаем временный файл для тестирования
    with tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8') as f:
        f.write(test_input)
        temp_file = f.name

    # Парсим файл
    config_data = parse_custom_config(temp_file)
    os.remove(temp_file)  # Удаляем временный файл после теста

    # Проверяем, что возникла ошибка на неизвестную константу
    assert config_data is None


# Тестирование функции generate_toml
def test_generate_toml():
    config_data = [
        ("name", "Даниил", "Объявление имени пользователя"),
        ("age", 18, None),
        ("copy_name", "Даниил", None),
        ("features", ["feature1", "feature2", "Даниил", 42], None)
    ]

    expected_output = '''name = "Даниил" # Объявление имени пользователя
age = 18
copy_name = "Даниил"
features = ["feature1", "feature2", "Даниил", 42]'''

    toml_output = generate_toml(config_data)

    assert toml_output.strip() == expected_output.strip()


# Тестирование обработки пустого файла
def test_parse_empty_file():
    with tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8') as f:
        temp_file = f.name

    # Парсим пустой файл
    config_data = parse_custom_config(temp_file)
    os.remove(temp_file)  # Удаляем временный файл после теста

    assert config_data == []


# Тестирование обработки комментирования
def test_comment_handling():
    test_input = '''set name = @"John" // Это имя
                    set age = 25 // Это возраст'''

    # Создаем временный файл для тестирования
    with tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8') as f:
        f.write(test_input)
        temp_file = f.name

    # Парсим файл
    config_data = parse_custom_config(temp_file)
    os.remove(temp_file)  # Удаляем временный файл после теста

    assert config_data[0][2] == "Это имя"
    assert config_data[1][2] == "Это возраст"


# Тест на генерацию TOML с комментариями
def test_generate_toml_with_comments():
    config_data = [
        ("name", "John", "Это имя"),
        ("age", 25, "Это возраст")
    ]

    expected_output = '''name = "John" # Это имя
age = 25 # Это возраст'''

    toml_output = generate_toml(config_data)

    assert toml_output.strip() == expected_output.strip()



def test_empty_values(tmp_path):
    source = tmp_path / "input.txt"
    source.write_text('set count = 0\nset name = @""\nset values = {}\n'
                      'set copy = ?[values]\n', encoding="utf-8")
    config = parse_custom_config(source)
    assert config == [("count", 0, None), ("name", "", None), ("values", [], None),
                      ("copy", [], None)]
    assert generate_toml(config) == 'count = 0\nname = ""\nvalues = []\ncopy = []'


def test_strings_and_nested_arrays(tmp_path):
    source = tmp_path / "input.txt"
    source.write_text('set url = @"https://example.org" // URL\n'
                      'set values = { @"Москва, Россия", @"{a}", { ?[url], {}, 0 }, @"//" }\n',
                      encoding="utf-8")
    config = parse_custom_config(source)
    assert config == [("url", "https://example.org", "URL"),
                      ("values", ["Москва, Россия", "{a}", ["https://example.org", [], 0], "//"], None)]
    assert generate_toml(config) == ('url = "https://example.org" # URL\n'
                                    'values = ["Москва, Россия", "{a}", ["https://example.org", [], 0], "//"]')


def test_numbers(tmp_path):
    source = tmp_path / "input.txt"
    source.write_text('set numbers = {-12, +7, -.5, +1.25, 0, 01, .5, 2.0}\n', encoding="utf-8")
    config = parse_custom_config(source)
    assert config == [("numbers", [-12, 7, -0.5, 1.25, 0, 1, 0.5, 2.0], None)]
    assert generate_toml(config) == 'numbers = [-12, 7, -0.5, 1.25, 0, 1, 0.5, 2.0]'


def test_escaping_toml_strings(tmp_path):
    source = tmp_path / "input.txt"
    value = "C:\\new\\test\t\x01\x7f"
    source.write_text(f'set path = @"{value}"\n', encoding="utf-8")
    config = parse_custom_config(source)
    assert config == [("path", value, None)]
    assert generate_toml(config) == r'path = "C:\\new\\test\t\u0001\u007F"'
    assert generate_toml([("quote", 'a"b', None)]) == r'quote = "a\"b"'


def test_standalone_comments_and_trailing_comma(tmp_path):
    source = tmp_path / "input.txt"
    source.write_text('//\n// Заголовок\n\nset values = {1, 2,} //\n', encoding="utf-8")
    config = parse_custom_config(source)
    assert config == [(None, None, ""), (None, None, " Заголовок"), ("values", [1, 2], "")]
    assert generate_toml(config) == '#\n# Заголовок\nvalues = [1, 2] #'


@pytest.mark.parametrize("value", [
    '@"незакрытая строка', '@"a" @"b"', '{1,,2}', '{,}', '{1 2}', '{1, {2}',
    '{1}}', '12xyz', '?[bad-name]', '1.2.3', '9' * 400 + '.0',
])
def test_malformed_values(tmp_path, capsys, value):
    source = tmp_path / "input.txt"
    source.write_text(f'set good = 1\nset bad = {value}\n', encoding="utf-8")
    assert parse_custom_config(source) is None
    assert "Ошибка синтаксиса в строке 2" in capsys.readouterr().out


def test_duplicate_constant(tmp_path, capsys):
    source = tmp_path / "input.txt"
    source.write_text('set count = 0\nset count = 1\n', encoding="utf-8")
    assert parse_custom_config(source) is None
    assert "Повторное объявление константы: count" in capsys.readouterr().out


if __name__ == "__main__":
    pytest.main([__file__])
