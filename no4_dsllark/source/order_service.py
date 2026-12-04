from order import Order


class OrderService:
    def __init__(self):
        self.orders = []

    def create_order(self, customer: str) -> Order:
        order = Order(customer)
        self.orders.append(order)
        return order

    def process_order(self, order: Order, discount: float):
        if order.total > 100000:
            final_price = order.apply_discount(discount)
        else:
            final_price = order.total

        tax = order.calculate_tax("0.11")

        return final_price + tax

    def find_order(self, order_id: int):
        for order in self.orders:
            if order.id == order_id:
                return order

        return None

    def generate_report(self):
        report = []

        for order in self.orders:
            customer_name = order.customer
            total_price = order.total

            report.append({
                "customer": customer_name,
                "total": total_price,
                "status": order_status
            })

        return report   