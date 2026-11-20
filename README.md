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
python -m pyflakes gabung.py
python -m pylint gabung.py --disable=all --enable=E
python -m mypy --check-untyped-defs gabung.py
```
