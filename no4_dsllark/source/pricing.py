def calculate_bulk_price(products: list, discount: float) -> float:
    total = 0

    for product in products:
        total += product.price * product.quantity

    if discount > 0:
        total = total - discount

    return "Total: " + total