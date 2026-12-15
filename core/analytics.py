"""Small in-memory traffic history for the live dashboard."""
from collections import deque

class TrafficHistory:
    def __init__(self, max_points=60):
        self.download = deque(maxlen=max_points)
        self.upload = deque(maxlen=max_points)

    def add(self, download_bytes_per_sec, upload_bytes_per_sec):
        self.download.append(max(float(download_bytes_per_sec), 0.0))
        self.upload.append(max(float(upload_bytes_per_sec), 0.0))

    def values(self):
        return list(self.download), list(self.upload)

    def averages(self):
        down = sum(self.download) / len(self.download) if self.download else 0.0
        up = sum(self.upload) / len(self.upload) if self.upload else 0.0
        return down, up
