"""Data Manager - manages science and engineering data products."""


class DataManager:
    def __init__(self):
        self._data_products = []
        self._downlink_queue = []

    def register_product(self, product: dict):
        self._data_products.append(product)
        self._downlink_queue.append(product)

    def get_pending_downlink(self) -> list:
        return self._downlink_queue.copy()

    def mark_downlinked(self, product_id: str):
        self._downlink_queue = [p for p in self._downlink_queue
                                if p.get('id') != product_id]

    def get_statistics(self) -> dict:
        return {'total_products': len(self._data_products),
                'pending_downlink': len(self._downlink_queue)}
