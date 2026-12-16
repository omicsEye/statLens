from collections import Counter

from statlens.common import core
from statlens.common.core import MISSING, levels_in_order, matrix_of, select_rows, subjects
from statlens.common.input_spec import YES

# levels or time points written out one by one; more are abbreviated
MAX_LISTED = 8


class Study:

    def __init__(self, answers, header, rows, kept):
        at = {}
        for i, name in enumerate(header):
            at[name] = i

        def column(key):
            value = answers.get(key)
            if isinstance(value, str) and value in at:
                return value
            return None

        def values(col):
            if not col:
                return []
            out = []
            for row in rows:
                if at[col] < len(row):
                    out.append(row[at[col]])
                else:
                    out.append("")
            return out

        self.answers = answers
        self.n = len(rows)
        # e.g. "time_day = 0, 28", when the Design Card keeps a subset
        self.subset = kept.get("subset")

        self.group = column("main_condition_variable")
        self.time = column("time_variable")
        if answers.get("shared_biological_origin") == YES:
            self.unit = column("biological_unit_id_column")
        else:
            self.unit = None

        self.group_values = values(self.group)
        self.time_values = values(self.time)
        self.group_levels = levels_in_order([v for v in self.group_values if v not in MISSING])
        self.time_levels = levels_in_order([v for v in self.time_values if v not in MISSING])

        # the subjects: a blank value is not one subject, each blank row stands alone
        self.units = subjects(values(self.unit))
        self.n_units = len(self.units)

        # how many subjects have each number of samples
        sizes = Counter()
        for indexes in self.units.values():
            sizes[len(indexes)] += 1

        # subjects with more than one sample
        n_repeated = 0
        for size, n in sizes.items():
            if size > 1:
                n_repeated += n
        self.n_repeated = n_repeated
        self.repeated = n_repeated > 0

        if sizes:
            self.sizes = (min(sizes), max(sizes))
        else:
            self.sizes = None

        # subjects seen in more than one group
        if self.unit and self.group:
            crossing = 0
            for indexes in self.units.values():
                groups = set()
                for i in indexes:
                    groups.add(self.group_values[i])
                if len(groups) > 1:
                    crossing += 1
            self.crossing = crossing
        else:
            self.crossing = None

        # subjects that have every time point
        if self.unit and self.time:
            every_time = set(self.time_values)
            with_all_times = 0
            for indexes in self.units.values():
                times = set()
                for i in indexes:
                    times.add(self.time_values[i])
                if times == every_time:
                    with_all_times += 1
            self.with_all_times = with_all_times
        else:
            self.with_all_times = None

    def pair(self):
        compared = self.answers.get("comparison_group")
        reference = self.answers.get("reference_group")
        levels = self.group_levels
        if compared in levels and reference in levels and compared != reference:
            return compared, reference, "design card"
        if not levels:
            return None, None, None

        # the Design Card names no two groups: the reference is R's first level,
        # and the other group is known only when there are exactly two
        reference = levels[0]
        if len(levels) == 2:
            compared = levels[1]
        else:
            compared = None
        return compared, reference, "default"


def _q(name, what="variable"):
    if name:
        return f"“{name}”"
    return f"the {what} (not chosen)"


def _list(items, limit=MAX_LISTED):
    items = [str(x) for x in items]
    if len(items) <= limit:
        return ", ".join(items)
    first = ", ".join(items[:limit - 1])
    return f"{first}, … {items[-1]} ({len(items)} in all)"


def _plural(n, word):
    if n == 1:
        return word
    return word + "s"


def study_of(matrix_sample_ids, metadata_raw, answers):
    header, body, _ = core.read_metadata(metadata_raw)
    rows, _, kept = select_rows(answers, header, body, matrix_of(matrix_sample_ids))
    return Study(answers, header, rows, kept)
