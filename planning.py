"""Local financial questions and personal goal data helpers."""
import re
from datetime import date
from typing import NamedTuple

from ledger import summarize
from reports import period_bounds


class Answer(NamedTuple):
    period: str
    mode: str
    first: date
    last: date
    income: int
    expenses: int
    top_category: str | None
    held: int
    personal: int
    category: str | None
    category_total: int


def question_plan(question, default_period="Month", categories=None):
    words = question.casefold().replace("é", "e").replace("è", "e")
    period = default_period
    for key, pattern in (
        ("Day", r"\b(?:today|day|aujourd'hui|jour)\b|النهارده|اليوم|النهاردة"),
        ("Week", r"\b(?:week|weekly|semaine)\b|أسبوع|اسبوع"),
        ("Year", r"\b(?:year|yearly|annee|an)\b|سنة|السنه|السنة"),
        ("Month", r"\b(?:month|monthly|mois)\b|شهر"),
    ):
        if re.search(pattern, words):
            period = key
            break
    category = next((key for key, aliases in (categories or {}).items()
                     if any(re.search(r"\b" + re.escape(alias.casefold()) + r"\b", words)
                            for alias in aliases)), None)
    if category:
        mode = "category"
    elif re.search(r"\b(?:free|invest|afford|available|disponible|investir|acheter)\b|متاح|استثمر|أشتري|اشتري|فاضل", words):
        mode = "available"
    elif re.search(r"\b(?:held|others|autrui)\b|للغير|تخص حد", words):
        mode = "held"
    elif re.search(r"\b(?:balance|solde)\b|رصيد", words):
        mode = "balance"
    elif re.search(r"\b(?:goal|goals|objectif|objectifs)\b|هدفي|هدف|أهداف|اهداف", words):
        mode = "goals"
    elif re.search(r"\b(?:spending|spent|expense|expenses|depense|depenses|depensees)\b|مصاريف|مصروف|صرفت", words):
        mode = "expenses"
    elif re.search(r"\b(?:income|earn|earned|revenu|revenus)\b|دخل|قبض", words):
        mode = "income"
    elif re.search(r"\b(?:cash flow|summary|brief|resume|bilan|flux|money|finances)\b|ملخص|فلوسي|حركة الفلوس", words):
        mode = "summary"
    else:
        mode = "help"
    return period, mode, category


def answer(ledger, question, today, default_period="Month", categories=None):
    period, mode, category = question_plan(question, default_period, categories)
    first, last = period_bounds(today, period)
    income, by_category = summarize(ledger.rows_between(first, min(last, today)))
    personal, held = ledger.balances(today)
    return Answer(period, mode, first, min(last, today), income, sum(by_category.values()),
                  next(iter(by_category), None), held, personal, category, by_category.get(category, 0))
