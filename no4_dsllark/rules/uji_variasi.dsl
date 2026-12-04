CHECK FUNCTION Order.calculate_tax
    PARAM tax_rate TYPE int
    RETURN TYPE int
END

CHECK FUNCTION Order.hitung_pajak
    RETURN TYPE float
END

CHECK FUNCTION Order.apply_discount
    ARGUMENT 1 TYPE int
END