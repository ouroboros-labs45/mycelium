"""Small synthetic challenge set. Run with PYTHONPATH=backend. No network access."""
import json
from mycelium.business import Brief, understand

CASES = [
    ("Our print shop has rework and missed deadlines.", ["Quality", "Project delivery"]),
    ("We run a dental practice. No-shows leave the chairs empty.", ["Scheduling"]),
    ("We fabricate railings. We struggle with material wastage and delivery delays.", ["Resource use", "Delivery"]),
    ("Our gym is losing subscribers.", ["Retention"]),
    ("Our team rarely hears back because leads go cold.", ["Sales follow-up"]),
    ("Our volunteers leave unfilled shifts. Customers complain about slow replies.", ["Staffing", "Customer support"]),
    ("Our vendors deliver late. Our warehouses have stockouts.", ["Supplier coordination", "Inventory"]),
    ("We are consultants. Clients pay late.", ["Receivables"]),
    ("Our shipments reach buyers several days after the promised date.", ["Delivery"]),
    ("People reserve appointments but fail to turn up.", ["Scheduling"]),
    ("Customers settle their bills weeks after the due date.", ["Receivables"]),
    ("Bags of flour end up in the bin during mixing.", ["Resource use"]),
    ("The inbox fills up faster than we can answer it.", ["Customer support"]),
    ("Buyers tell us their packages arrive behind schedule.", ["Delivery"]),
    ("We have no late deliveries or quality issues.", []),
    ("The new roster solved our staff shortages.", []),
    ("We teach music to 250 students and have three branches.", []),
    ("Our shipments always arrive before the promised date.", []),
    ("We pay our suppliers on time.", []),
    ("We track delivery performance for clients.", []),
]


def evaluate():
    hits = extra = missed = exact = 0
    errors = []
    engines = set()
    for text, labels in CASES:
        result = understand(Brief(description=text))
        engines.add(result.engine)
        expected = set(labels)
        predicted = {s.queue for s in result.suggestions}
        hits += len(predicted & expected)
        extra += len(predicted - expected)
        missed += len(expected - predicted)
        exact += predicted == expected
        if predicted != expected:
            errors.append(dict(text=text, expected=labels, predicted=sorted(predicted)))
    return dict(engines=sorted(engines), cases=len(CASES), exact=exact, correct_labels=hits,
                extra_labels=extra, missed_labels=missed, errors=errors)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
