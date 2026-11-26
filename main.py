def calculate_distance_base_fare(distance_km, distance_slabs):
    """Calculate progressive base fare across distance slabs."""
    base_fare = 0.0
    previous_km = 0.0

    for upper_km, rate_per_km in distance_slabs:
        if distance_km > previous_km:
            slab_km = min(distance_km, upper_km) - previous_km
            base_fare += slab_km * rate_per_km
            previous_km = upper_km
        else:
            break

    return round(base_fare, 2)


def get_age_concession_rate(age, config):
    """Determine concession percentage based on passenger age."""
    if age < config["child_free_max_age"]:
        return 1.00  # 100% concession (no berth/seat charged in policy)
    if age <= config["child_half_max_age"]:
        return config["child_half_rate"]
    if age >= config["senior_min_age"]:
        return config["senior_rate"]
    return 0.0


def calculate_cancellation_penalty(ticket_fare, hours_before_departure, config):
    """Calculate cancellation penalty and refund based on hours before departure."""
    if hours_before_departure < 0:
        return round(ticket_fare, 2), 0.0

    penalty_rate = config["default_penalty_rate"]
    for min_hours, rate in config["cancellation_tiers"]:
        if hours_before_departure >= min_hours:
            penalty_rate = rate
            break

    penalty = round(ticket_fare * penalty_rate, 2)
    refund = round(max(ticket_fare - penalty, 0.0), 2)
    return penalty, refund


def calculate_passenger_fare(passenger, distance_km, travel_class, hours_before_departure, config):
    """Calculate individual passenger fare, reservation fee, and cancellation details."""
    base_fare = calculate_distance_base_fare(distance_km, config["distance_slabs"])
    class_multiplier = config["class_multipliers"][travel_class]
    class_fare = round(base_fare * class_multiplier, 2)

    concession_rate = get_age_concession_rate(passenger["age"], config)
    concession_amount = round(class_fare * concession_rate, 2)
    discounted_fare = round(class_fare - concession_amount, 2)

    reservation_fee = config["reservation_fees"][travel_class]
    total_ticket_fare = round(discounted_fare + reservation_fee, 2)

    if passenger.get("cancelled", False):
        penalty, refund = calculate_cancellation_penalty(total_ticket_fare, hours_before_departure, config)
    else:
        penalty, refund = 0.0, 0.0

    net_retained = round(total_ticket_fare - refund, 2)

    return {
        "name": passenger["name"],
        "age": passenger["age"],
        "class": travel_class,
        "base_fare": class_fare,
        "concession_pct": round(concession_rate * 100, 1),
        "concession": concession_amount,
        "res_fee": round(reservation_fee, 2),
        "ticket_fare": total_ticket_fare,
        "cancelled": passenger.get("cancelled", False),
        "penalty": penalty,
        "refund": refund,
        "net_retained": net_retained,
    }


def generate_booking_report(journey, config):
    """Process all passengers for a journey and print a formatted summary."""
    results = [
        calculate_passenger_fare(
            passenger=p,
            distance_km=journey["distance_km"],
            travel_class=journey["travel_class"],
            hours_before_departure=journey["hours_before_departure"],
            config=config,
        )
        for p in journey["passengers"]
    ]

    print("=" * 96)
    print(
        f"RAILWAY FARE & RESERVATION SUMMARY | {journey['origin']} -> {journey['destination']} "
        f"({journey['distance_km']} km) | Class: {journey['travel_class']}"
    )
    print("=" * 96)
    print(
        f"{'Passenger':<15} {'Age':>4} {'ClassFare':>10} {'Conc%':>6} {'ResFee':>7} "
        f"{'Ticket':>9} {'Status':<10} {'Penalty':>8} {'Refund':>8}"
    )
    print("-" * 96)

    total_tickets = 0.0
    total_penalties = 0.0
    total_refunds = 0.0
    total_net = 0.0

    for r in results:
        status = "Cancelled" if r["cancelled"] else "Confirmed"
        print(
            f"{r['name']:<15} {r['age']:>4} {r['base_fare']:>10.2f} {r['concession_pct']:>5.1f}% "
            f"{r['res_fee']:>7.2f} {r['ticket_fare']:>9.2f} {status:<10} {r['penalty']:>8.2f} {r['refund']:>8.2f}"
        )
        total_tickets += r["ticket_fare"]
        total_penalties += r["penalty"]
        total_refunds += r["refund"]
        total_net += r["net_retained"]

    print("-" * 96)
    print(f"Total Gross Ticket Value : ₹{total_tickets:.2f}")
    print(f"Total Cancellation Penalty : ₹{total_penalties:.2f}")
    print(f"Total Refund Due         : ₹{total_refunds:.2f}")
    print(f"Net Payable / Retained   : ₹{total_net:.2f}")
    print("=" * 96 + "\n")


def main():
    fare_config = {
        "distance_slabs": [
            (100.0, 0.80),          # First 100 km @ ₹0.80/km
            (300.0, 0.65),          # Next 200 km (101-300) @ ₹0.65/km
            (600.0, 0.55),          # Next 300 km (301-600) @ ₹0.55/km
            (float("inf"), 0.45),   # Beyond 600 km @ ₹0.45/km
        ],
        "class_multipliers": {
            "SL": 1.0,
            "3A": 2.2,
            "2A": 3.2,
            "1A": 4.8,
        },
        "reservation_fees": {
            "SL": 20.0,
            "3A": 40.0,
            "2A": 50.0,
            "1A": 60.0,
        },
        "child_free_max_age": 5,
        "child_half_max_age": 11,
        "child_half_rate": 0.50,
        "senior_min_age": 60,
        "senior_rate": 0.40,
        # Ordered from highest hours before departure to lowest
        "cancellation_tiers": [
            (48, 0.15),             # 48+ hours before departure -> 15% penalty
            (24, 0.25),             # 24 to <48 hours -> 25% penalty
            (4, 0.50),              # 4 to <24 hours -> 50% penalty
        ],
        "default_penalty_rate": 1.00,  # <4 hours before departure -> 100% penalty
    }

    journey_data = {
        "origin": "Vijayawada",
        "destination": "Bengaluru",
        "distance_km": 640.0,
        "travel_class": "3A",
        "hours_before_departure": 30,
        "passengers": [
            {"name": "Suresh Babu", "age": 64, "cancelled": False},
            {"name": "Kavitha Devi", "age": 34, "cancelled": False},
            {"name": "Rohan Kumar", "age": 9, "cancelled": True},
            {"name": "Aarav Kumar", "age": 3, "cancelled": False},
        ],
    }

    generate_booking_report(journey_data, fare_config)


if __name__ == "__main__":
    main()
