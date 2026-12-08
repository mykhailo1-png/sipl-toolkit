# SIPL Language Toolkit

Інструментарій для навчальної імперативної мови програмування **SIPL** (Simple Imperative Programming Language): синтаксичний аналізатор, побудовник AST/CST, інтерпретатор із покроковим трасуванням та візуалізатор дерев розбору.

## Можливості

- **Синтаксичний аналіз (`CORE-01`, `CORE-02`)**: формальна БНФ-граматика (`sipl.lark`), розбір алгоритмом Ерлі (CST) та побудова абстрактного синтаксичного дерева (AST) із прив'язкою координат вихідного коду (`SourceSpan`).
- **Інтерпретатор і трасування (`CORE-03`, `CORE-04`)**: виконання програм `SIPL`, підтримка початкового стану змінних, покроковий запис станів (`TraceStep`), захист від нескінченних циклів (`--max-steps`) та діагностика помилок виконання.
- **CLI-утиліта (`CORE-05`)**: команди `sipl check`, `sipl parse`, `sipl run`, `sipl trace`, `sipl visualize` із підтримкою машиночитаного виводу `--json`.
- **Візуалізація (`VIS-01`, `VIS-02`)**: рендеринг дерева виведення (CST) та AST у форматах `text`, `json`, `dot` (Graphviz), `svg` та інтерактивний `html`.
- **Тестування та CI (`CORE-06`, `REL-01`)**: набір автотестів `pytest` на 20 еталонних прикладах (`examples/valid` та `examples/invalid`) і автоматична перевірка в GitHub Actions.

## Встановлення

```bash
git clone [https://github.com/](https://github.com/)<your-username>/sipl-toolkit.git
cd sipl-toolkit
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -e .
```

## Використання CLI

### 1. Перевірка синтаксису
```bash
sipl check examples/valid/07_factorial.sipl
```

### 2. Побудова AST або CST
```bash
sipl parse examples/valid/05_if_else.sipl
sipl parse examples/valid/05_if_else.sipl --cst
```

### 3. Виконання та трасування
```bash
sipl run examples/valid/07_factorial.sipl --state N=5
sipl trace examples/valid/08_gcd.sipl --state "A=48,B=18"
sipl run examples/valid/10_fibonacci.sipl --state '{"N": 7}' --json
```

### 4. Візуалізація CST та AST
```bash
# Псевдографіка в терміналі
sipl visualize examples/valid/05_if_else.sipl --tree ast --format text

# Векторна діаграма SVG та інтерактивний переглядач HTML
sipl visualize examples/valid/05_if_else.sipl --tree ast --format svg -o ast.svg
sipl visualize examples/valid/05_if_else.sipl --tree cst --format html -o cst.html
```

## Структура проєкту

```text
sipl-toolkit/
├── .github/workflows/ci.yml        # GitHub Actions CI
├── examples/
│   ├── valid/                      # 10 коректних програм на SIPL
│   └── invalid/                    # 10 прикладів із синтаксичними помилками
├── src/sipl_toolkit/
│   ├── grammar/sipl.lark           # Формальна БНФ-граматика SIPL
│   ├── ast.py                      # Вузли AST та SourceSpan
│   ├── parser.py                   # CST-парсер і трансформер в AST
│   ├── interpreter.py              # Інтерпретатор і трасувальник
│   ├── visualizer.py               # Генератор text / JSON / DOT / SVG / HTML
│   └── cli.py                      # Точка входу CLI (команда sipl)
├── tests/                          # Автотести pytest
└── pyproject.toml                  # Конфігурація пакета
```

## Запуск тестів

```bash
pip install pytest pytest-cov
pytest --cov=sipl_toolkit --cov-report=term-missing
```