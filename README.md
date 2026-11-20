## install requirements
```
python -m pip install -r requirements.txt
```

## membuat parse tree
```
python parse_tree.py
```

## semantic analysis
```
python analyzer.py
python -m pyflakes src\full.py
python -m pylint src\full.py --disable=all --enable=E
python -m mypy --check-untyped-defs src\full.py
```
