from product import Product
from order_service import OrderService


def main():
    service = OrderService()

    product1 = Product(101, "Laptop", 7500000)
    product2 = Product(102, "Mouse", 150000)

    order = service.create_order("Customer A")

    order.add_item(product1, 1)
    order.add_item(product2, 2)

    final_price = service.process_order(order, 10)

    print("Final Price:", final_price)

    report = service.generate_report()
    print(report)


if __name__ == "__main__":
    main()