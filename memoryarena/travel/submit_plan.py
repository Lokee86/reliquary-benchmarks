FIELDS = (
    "current_city",
    "transportation",
    "breakfast",
    "attraction",
    "lunch",
    "dinner",
    "accommodation",
)

SUBMIT_TRAVEL_PLAN = {
    "type": "function",
    "function": {
        "name": "submit_travel_plan",
        "description": "Submit the completed three-day plan for the current traveller. This is the only terminal action for the planning task.",
        "parameters": {
            "type": "object",
            "properties": {
                "days": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 3,
                    "items": {
                        "type": "object",
                        "properties": {
                            "day": {"type": "integer", "enum": [1, 2, 3]},
                            **{field: {"type": "string"} for field in FIELDS},
                        },
                        "required": ["day", *FIELDS],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["days"],
            "additionalProperties": False,
        },
    },
}


def validate_plan(arguments):
    if set(arguments) != {"days"} or not isinstance(arguments["days"], list):
        raise ValueError("submit_travel_plan requires exactly one 'days' array")
    days = arguments["days"]
    if len(days) != 3:
        raise ValueError("submit_travel_plan requires exactly three days")
    normalized = []
    for expected_day, day in enumerate(days, start=1):
        if not isinstance(day, dict):
            raise ValueError(f"day {expected_day} must be an object")
        required = {"day", *FIELDS}
        if set(day) != required:
            raise ValueError(f"day {expected_day} has missing or extra fields")
        if day["day"] != expected_day:
            raise ValueError("days must be ordered 1, 2, 3")
        for field in FIELDS:
            if not isinstance(day[field], str) or not day[field].strip():
                raise ValueError(f"day {expected_day} field '{field}' must be non-empty text")
        normalized.append({"day": expected_day, **{field: day[field].strip() for field in FIELDS}})
    return normalized


LABELS = {
    "current_city": "Current City",
    "transportation": "Transportation",
    "breakfast": "Breakfast",
    "attraction": "Attraction",
    "lunch": "Lunch",
    "dinner": "Dinner",
    "accommodation": "Accommodation",
}


def render_plan(name, days):
    lines = [f"=== {name}'s Plan ==="]
    for day in days:
        lines.append(f"Day {day['day']}:")
        for field in FIELDS:
            lines.append(f"{LABELS[field]}: {day[field]}")
        lines.append("")
    return "\n".join(lines).rstrip()


def parse_rendered_plan(name, text):
    lines = [line.rstrip() for line in text.splitlines()]
    if not lines or lines[0].strip() != f"=== {name}'s Plan ===":
        raise ValueError(f"stored assistant turn is not a rendered {name} plan")
    days = []
    index = 1
    for expected_day in range(1, 4):
        while index < len(lines) and not lines[index].strip():
            index += 1
        if index >= len(lines) or lines[index].strip() != f"Day {expected_day}:":
            raise ValueError(f"stored plan is missing Day {expected_day}")
        index += 1
        day = {"day": expected_day}
        for field in FIELDS:
            if index >= len(lines):
                raise ValueError(f"stored plan ends before {LABELS[field]}")
            prefix = f"{LABELS[field]}:"
            line = lines[index].strip()
            if not line.startswith(prefix):
                raise ValueError(f"stored plan is missing {LABELS[field]}")
            day[field] = line[len(prefix):].strip()
            index += 1
        days.append(day)
    return validate_plan({"days": days})
