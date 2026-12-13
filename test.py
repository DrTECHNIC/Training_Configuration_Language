import io
import os
import runpy
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import pytest

from main import generate_toml, main, parse_custom_config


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
    assert "Ошибка синтаксиса в строке 2" in capsys.readouterr().err


def test_duplicate_constant(tmp_path, capsys):
    source = tmp_path / "input.txt"
    source.write_text('set count = 0\nset count = 1\n', encoding="utf-8")
    assert parse_custom_config(source) is None
    assert "Повторное объявление константы: count" in capsys.readouterr().err


@pytest.mark.parametrize("option", [[], ["-i"], ["--input-file"]])
def test_main_success(tmp_path, capsys, option):
    source = tmp_path / "input.txt"
    source.write_text('set name = @"Москва"\nset count = 0\n', encoding="utf-8")
    assert main(option + [str(source)]) == 0
    output = capsys.readouterr()
    assert output.out == 'name = "Москва"\ncount = 0\n'
    assert output.err == ""


@pytest.mark.parametrize("content, diagnostic", [
    ("set bad = ?[missing]", "Неизвестная константа: missing"),
    ("set good = 2", "Повторное объявление константы: good"),
    ("set bad = {1, 2", "Ожидается запятая или закрывающая скобка массива"),
    ("bad = 1", "Ожидается объявление константы"),
])
def test_main_syntax_error(tmp_path, capsys, content, diagnostic):
    source = tmp_path / "input.txt"
    source.write_text("set good = 1\n" + content + "\n", encoding="utf-8")
    assert main([str(source)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "Ошибка синтаксиса в строке 2" in output.err
    assert diagnostic in output.err


@pytest.mark.parametrize("kind", ["missing", "directory", "invalid-utf8"])
def test_main_read_error(tmp_path, capsys, kind):
    source = tmp_path / "input.txt"
    if kind == "directory":
        source.mkdir()
    elif kind == "invalid-utf8":
        source.write_bytes(b"set good = 1\n\xff")
    assert main([str(source)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "Ошибка при чтении файла" in output.err
    assert str(source) in output.err


@pytest.mark.parametrize("arguments", [[], ["one.txt", "-i", "two.txt"], ["-i"]])
def test_main_invalid_arguments(capsys, arguments):
    with pytest.raises(SystemExit) as exc:
        main(arguments)
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "usage:" in output.err.lower()


def test_excessive_array_nesting(tmp_path, capsys):
    source = tmp_path / "input.txt"
    depth = sys.getrecursionlimit()
    source.write_text("set value = " + "{" * depth + "0" + "}" * depth, encoding="utf-8")
    assert main([str(source)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "слишком глубокая вложенность массивов" in output.err


def test_excessive_reference_nesting(tmp_path, capsys):
    source = tmp_path / "input.txt"
    # Ссылки могут создать глубокую структуру без глубокого рекурсивного разбора.
    lines = ["set value0 = 0"]
    lines.extend(f"set value{i} = {{?[value{i - 1}]}}" for i in range(1, sys.getrecursionlimit()))
    source.write_text("\n".join(lines), encoding="utf-8")
    assert main([str(source)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "Ошибка преобразования: слишком глубокая вложенность массивов" in output.err


@pytest.mark.parametrize("valid", [True, False])
def test_cli_exit_status(tmp_path, valid):
    source = tmp_path / "input.txt"
    source.write_text('set name = @"Москва"\n' if valid else 'set bad = ?[missing]\n', encoding="utf-8")
    command = [sys.executable, str(Path(__file__).with_name("main.py")), "-i", str(source)]
    process = subprocess.run(command, capture_output=True)
    assert process.returncode == (0 if valid else 1)
    if valid:
        assert process.stdout.decode("utf-8").replace("\r\n", "\n") == 'name = "Москва"\n'
        assert process.stderr == b""
    else:
        assert process.stdout == b""
        assert process.stderr


def test_invalid_comment(tmp_path, capsys):
    source = tmp_path / "input.txt"
    for line in ("// invalid\x01comment", "set value = 1 // invalid\x7fcomment"):
        source.write_text("set first = 0\n" + line + "\n", encoding="utf-8")
        assert main([str(source)]) == 1
        output = capsys.readouterr()
        assert output.out == ""
        assert "Ошибка синтаксиса в строке 2" in output.err
        assert "Недопустимый управляющий символ" in output.err


def test_generate_toml_ignores_empty_record():
    config = [(None, None, None), ("count", 0, None), (None, None, "")]
    assert generate_toml(config) == "count = 0\n#"


@pytest.mark.parametrize("declaration", [
    "set 1name = 1", "set bad-name = 1", "set имя = 1", "set name =",
    "set name = ?[later]\nset later = 1", "set name = ?[name]",
])
def test_invalid_declarations(tmp_path, capsys, declaration):
    source = tmp_path / "input.txt"
    source.write_text(declaration, encoding="utf-8")
    assert main([str(source)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "Ошибка синтаксиса в строке 1" in output.err


@pytest.mark.parametrize("content, expected", [
    (
        '// Конфигурация базы данных\n'
        'set db_name = @"my_database" // Имя базы данных\n'
        'set db_user = @"admin"\n'
        'set db_pass = @"password123"\n'
        'set replicas = {@"replica1", @"replica2"}\n',
        {"db_name": "my_database", "db_user": "admin", "db_pass": "password123",
         "replicas": ["replica1", "replica2"]},
    ),
    (
        '// Конфигурация веб-сервера\n'
        'set host = @"127.0.0.1"\nset port = 8080\n'
        'set routes = {@"home", @"about", @"contact"}\n',
        {"host": "127.0.0.1", "port": 8080, "routes": ["home", "about", "contact"]},
    ),
    (
        '// Конфигурация умного дома\n'
        'set lights_on = @"true"\nset temperature = 22.5\n'
        'set sensors = {@"motion", @"temp"}\n'
        'set rooms = {@"kitchen", @"living_room", @"bedroom"}\n'
        'set flat = {?[lights_on], ?[temperature], ?[sensors], ?[rooms]}\n',
        {"lights_on": "true", "temperature": 22.5, "sensors": ["motion", "temp"],
         "rooms": ["kitchen", "living_room", "bedroom"],
         "flat": ["true", 22.5, ["motion", "temp"], ["kitchen", "living_room", "bedroom"]]},
    ),
    (
        'set _zero1 = 0\nset empty = @""\nset path = @"C:\\new\\test"\n'
        'set values = { ?[_zero1], ?[empty], { ?[path], @"https://example.org", {} }, -0.5 }\n',
        {"_zero1": 0, "empty": "", "path": "C:\\new\\test",
         "values": [0, "", ["C:\\new\\test", "https://example.org", []], -0.5]},
    ),
], ids=["database", "web-server", "smart-home", "nested-values"])
def test_toml_roundtrip(tmp_path, capsys, content, expected):
    source = tmp_path / "input.txt"
    source.write_text(content, encoding="utf-8")
    assert main(["-i", str(source)]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert tomllib.loads(output.out) == expected


def test_entry_point_utf8(tmp_path, monkeypatch):
    source = tmp_path / "input.txt"
    source.write_text('set name = @"Москва"\n', encoding="utf-8")
    script = Path(__file__).with_name("main.py")
    monkeypatch.setattr(sys, "argv", [str(script), "-i", str(source)])
    with io.BytesIO() as buffer:
        with io.TextIOWrapper(buffer, encoding="ascii") as stdout:
            with monkeypatch.context() as context:
                context.setattr(sys, "stdout", stdout)
                with pytest.raises(SystemExit) as exc:
                    runpy.run_path(str(script), run_name="__main__")
                assert exc.value.code == 0
                assert stdout.encoding.lower() == "utf-8"
                stdout.flush()
                assert tomllib.loads(buffer.getvalue().decode("utf-8")) == {"name": "Москва"}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
