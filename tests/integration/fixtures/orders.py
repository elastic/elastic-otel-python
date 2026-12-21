# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0


class OrderService:
    def checkout_total(self, item_count, unit_price):
        return item_count * unit_price

    def checkout_status(self, order_id):
        return "ready"

    def cancel(self, order_id):
        return "cancelled"


def receipt(order_id):
    return f"receipt-{order_id}"
