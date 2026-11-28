class DecisionError(Exception):
    """Рішення моделі неможливо виконати: невалідний JSON, невідома дія, хибні аргументи."""


class ModelCallError(Exception):
    """Тимчасовий збій виклику моделі (HTTP 429 або 5xx): виклик можна повторити."""
