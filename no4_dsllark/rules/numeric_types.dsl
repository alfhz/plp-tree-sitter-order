# Aturan pemeriksaan tipe numerik (int / float) - Order Management System

CHECK FUNCTION Product.__init__
    PARAM product_id TYPE int
    PARAM price TYPE float
    ARGUMENT 1 TYPE int
    ARGUMENT 3 TYPE float
END

CHECK FUNCTION Order.add_item
    PARAM quantity TYPE int
    ARGUMENT 2 TYPE int
    OPERANDS NUMERIC
END

CHECK FUNCTION Order.apply_discount
    PARAM percentage TYPE float
    RETURN TYPE float
    ARGUMENT 1 TYPE float
    OPERANDS NUMERIC
END

CHECK FUNCTION Order.calculate_tax
    PARAM tax_rate TYPE float
    RETURN TYPE float
    ARGUMENT 1 TYPE float
    OPERANDS NUMERIC
END

CHECK FUNCTION OrderService.process_order
    PARAM discount TYPE float
    ARGUMENT 2 TYPE float
    OPERANDS NUMERIC
END

CHECK FUNCTION calculate_bulk_price
    PARAM discount TYPE float
    RETURN TYPE float
    OPERANDS NUMERIC
END