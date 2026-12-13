import argparse
import json
import math
import re
import sys


NAME = r"[_a-zA-Z][_a-zA-Z0-9]*"
NUMBER = re.compile(r"[+-]?(?:[0-9]*\.[0-9]+|[0-9]+)")
DECLARATION = re.compile(rf"set\s+({NAME})\s*=\s*")
REFERENCE = re.compile(rf"\?\[({NAME})\]")


def parse_custom_config(input_file):
    """Читает конфигурацию; при ошибке сообщает о ней в stderr и возвращает None."""
    config_data = []
    constants = {}

    def skip_spaces(text, position):
        while position < len(text) and text[position].isspace():
            position += 1
        return position

    def parse_value(text, position):
        position = skip_spaces(text, position)
        if text.startswith('@"', position):
            end = text.find('"', position + 2)
            if end == -1:
                raise ValueError("Незакрытая строка.")
            return text[position + 2:end], end + 1
        if text.startswith("{", position):
            values = []
            position = skip_spaces(text, position + 1)
            if text.startswith("}", position):
                return values, position + 1
            while True:
                value, position = parse_value(text, position)
                values.append(value)
                position = skip_spaces(text, position)
                if text.startswith("}", position):
                    return values, position + 1
                if not text.startswith(",", position):
                    raise ValueError("Ожидается запятая или закрывающая скобка массива.")
                position = skip_spaces(text, position + 1)
                # Сохраняем допускавшуюся ранее завершающую запятую.
                if text.startswith("}", position):
                    return values, position + 1
        reference = REFERENCE.match(text, position)
        if reference:
            key = reference.group(1)
            if key not in constants:
                raise ValueError(f"Неизвестная константа: {key}")
            return constants[key], reference.end()
        number = NUMBER.match(text, position)
        if number:
            literal = number.group()
            if "." in literal:
                value = float(literal)
                if not math.isfinite(value):
                    raise ValueError("Число выходит за диапазон вещественных значений.")
            else:
                value = int(literal)
            return value, number.end()
        raise ValueError(f"Неверное значение: {text[position:]}")

    def parse_comment(text):
        if any(ord(char) < 32 and char != "\t" or ord(char) == 127 for char in text):
            raise ValueError("Недопустимый управляющий символ в комментарии.")
        return text

    try:
        with open(input_file, 'r', encoding="utf-8") as f:
            for line_number, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    if line.startswith("//"):
                        config_data.append((None, None, parse_comment(line[2:])))
                        continue
                    match = DECLARATION.match(line)
                    if not match:
                        raise ValueError("Ожидается объявление константы.")
                    key = match.group(1)
                    if key in constants:
                        raise ValueError(f"Повторное объявление константы: {key}")
                    value, position = parse_value(line, match.end())
                    remainder = line[position:].strip()
                    comment = None
                    if remainder.startswith("//"):
                        comment = parse_comment(remainder[2:].strip())
                    elif remainder:
                        raise ValueError(f"Лишние символы после значения: {remainder}")
                    constants[key] = value
                    config_data.append((key, value, comment))
                except RecursionError:
                    print(f"Ошибка синтаксиса в строке {line_number}: слишком глубокая вложенность массивов.",
                          file=sys.stderr)
                    return None
                except ValueError as exc:
                    print(f"Ошибка синтаксиса в строке {line_number}: {exc}", file=sys.stderr)
                    return None
    except (OSError, UnicodeError) as exc:
        print(f"Ошибка при чтении файла '{input_file}': {exc}", file=sys.stderr)
        return None

    return config_data


def generate_toml(config_data):
    """Формирует TOML из разобранных объявлений и комментариев."""
    lines = []

    def format_value(value):
        if isinstance(value, str):
            # JSON-экранирование совпадает с TOML для этих строк, кроме DEL.
            return json.dumps(value, ensure_ascii=False).replace("\x7f", r"\u007F")
        if isinstance(value, list):
            return "[" + ", ".join(format_value(item) for item in value) + "]"
        return str(value)

    for key, value, comment in config_data:
        if key is not None:
            line = f"{key} = {format_value(value)}"
            if comment is not None:
                line += f" # {comment}" if comment else " #"
        elif comment is not None:
            line = f"#{comment}"
        else:
            continue
        lines.append(line)

    return "\n".join(lines)


def main(argv=None):
    """Преобразует файл и возвращает код завершения."""
    parser = argparse.ArgumentParser(description="Преобразование учебного конфигурационного языка в TOML.")
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("input_file", nargs="?", help="Путь к входному файлу конфигурации")
    inputs.add_argument("-i", "--input-file", dest="input_option", help="Путь к входному файлу конфигурации")
    args = parser.parse_args(argv)

    config_data = parse_custom_config(args.input_file or args.input_option)
    if config_data is None:
        return 1

    try:
        toml_output = generate_toml(config_data)
    except RecursionError:
        print("Ошибка преобразования: слишком глубокая вложенность массивов.", file=sys.stderr)
        return 1
    print(toml_output)
    return 0


if __name__ == "__main__":
    # TOML использует UTF-8, в том числе при перенаправлении stdout в файл.
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
