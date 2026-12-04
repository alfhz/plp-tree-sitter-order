from product import Product


class Order:
    def __init__(self, customer: str):
        self.customer = customer
        self.items = []
        self.total = 0.0

    def add_item(self, product: Product, quantity: int):
        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        self.items.append({
            "product": product,
            "quantity": quantity
        })

        self.total += product.price * quantity

    def apply_discount(self, percentage: float) -> float:
        if percentage < 0 or percentage > 100:
            raise ValueError("Invalid discount")

        discount = self.total * percentage / 100
        return self.total - discount

    def calculate_tax(self, tax_rate: float) -> float:
        tax = self.total * tax_rate
        return tax