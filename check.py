"""Проверка записей: python check.py"""
import sys

from model import load

sys.stdout.reconfigure(encoding="utf-8")
recs, errors = load()
print("\n".join(errors) if errors else f"Всё в порядке, записей: {len(recs)}")
sys.exit(bool(errors))
