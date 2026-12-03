class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return iter(self.rows)

    def first(self):
        return self.rows[0] if self.rows else None

    def __iter__(self):
        return iter(self.rows)


class FakeDB:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.queries = []

    def execute(self, query):
        self.queries.append(query)
        return FakeResult(self.rows)
