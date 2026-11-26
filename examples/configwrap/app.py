# Copyright Elasticsearch B.V. and/or licensed to Elasticsearch B.V. under one
# or more contributor license agreements. See the NOTICE file distributed with
# this work for additional information regarding copyright
# ownership. Elasticsearch B.V. licenses this file to you under
# the Apache License, Version 2.0 (the "License"); you may
# not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from flask import Flask

app = Flask(__name__)


class OrderService:
    def checkout_total(self, item_count: int, unit_price_cents: int) -> int:
        return item_count * unit_price_cents

    def checkout_summary(self, item_count: int, total_cents: int) -> dict[str, int]:
        return {"item_count": item_count, "total_cents": total_cents}


orders = OrderService()


@app.get("/checkout/<int:item_count>")
def checkout(item_count: int) -> dict[str, int]:
    total_cents = orders.checkout_total(item_count, unit_price_cents=1999)
    return orders.checkout_summary(item_count, total_cents)
