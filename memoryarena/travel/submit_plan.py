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


def render_plan(name, days):
    labels = {
        "current_city": "Current City",
        "transportation": "Transportation",
        "breakfast": "Breakfast",
        "attraction": "Attraction",
        "lunch": "Lunch",
        "dinner": "Dinner",
        "accommodation": "Accommodation",
    }
    lines = [f"=== {name}'s Plan ==="]
    for day in days:
        lines.append(f"Day {day['day']}:")
        for field in FIELDS:
            lines.append(f"{labels[field]}: {day[field]}")
        lines.append("")
    return "\n".join(lines).rstrip()
