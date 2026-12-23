import logging as log
import json


class Location:
    def __init__(self, id, type, x, y, z):
        try:
            self.id = int(id)
        except ValueError:
            log.error(f"Invalid value for 'id': {id}")
            raise ValueError(f"Invalid value for 'id': {id}")

        self.type = str(type)

        try:
            self.x = float(x)
        except ValueError:
            log.error(f"Invalid value for 'x': {x}")
            raise ValueError(f"Invalid value for 'x': {x}")

        try:
            self.y = float(y)
        except ValueError:
            log.error(f"Invalid value for 'y': {y}")
            raise ValueError(f"Invalid value for 'y': {y}")

        try:
            self.z = float(z)
        except ValueError:
            log.error(f"Invalid value for 'z': {z}")
            raise ValueError(f"Invalid value for 'z': {z}")

    def __str__(self):
        return f"{self.type}_{self.id!r}({self.x!r},{self.y!r},{self.z!r})"

    def __repr__(self):
        return f"Location(id={self.id}, type='{self.type}', x={self.x}, y={self.y}, z={self.z})"

    def to_dict(self):
        return {"id": self.id, "type": self.type, "x": self.x, "y": self.y, "z": self.z}

    @classmethod
    def from_json(cls, json_str):
        data = json.loads(json_str)
        return cls(**data)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)
