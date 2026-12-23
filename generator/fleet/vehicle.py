import json
from typing import List, Optional
from generator.layout.location import Location
import logging as log
import random


class Vehicle:
    def __init__(self, id: int, type: str, hub: Optional[Location] = None, capacity: Optional[int] = None, 
                 speed: int = 1, cost: Optional[float] = None, equipment: Optional[List[str]] = None, 
                 skill: Optional[str] = None, isolated: bool = False, s_start: Optional[int] = None, 
                 s_end: Optional[int] = None, b_start: Optional[int] = None, b_end: Optional[int] = None):
        """
        Initializes a new vehicle object.

        :param id: Unique identification number of the vehicle.
        :param type: Vehicle type.
        :param hub: Hub, i.e., home location of the vehicle (of type Location).
        :param capacity: Capacity of the vehicle.
        :param speed: Speed of the vehicle.
        :param cost: Cost of the vehicle.
        :param equipment: List of equipment features.
        :param skill: Specific abilities or skill of the vehicle.
        :param isolated: Indicates whether the vehicle operates under isolation.
        :param s_start: Start time of the shift.
        :param s_end: End time of the shift.
        :param b_start: Start of the break.
        :param b_end: End of the break.
        """
        self.id = id
        self.type = type
        self.hub = hub
        self.capacity = capacity
        self.speed = speed
        self.cost = cost
        self.isolated = isolated
        self.equipment = equipment or []
        self.skill = skill
        self.s_start = s_start
        self.s_end = s_end
        self.b_start = b_start
        self.b_end = b_end

    def __repr__(self):
        hub_id = self.hub.id if isinstance(self.hub, Location) else self.hub
        return (f"Vehicle(id={self.id}, type='{self.type}', hub={hub_id}, speed={self.speed}, cost={self.cost}, "
                f"isolated={self.isolated}, skill={self.skill}, equipment={self.equipment}, capacity={self.capacity}, "
                f"s_start={self.s_start}, s_end={self.s_end}, b_start={self.b_start}, b_end={self.b_end})")

    def __str__(self):
        hub_id = self.hub.id if isinstance(self.hub, Location) else self.hub
        return (f"Vehicle ID: {self.id}, Type: {self.type}, Hub: {hub_id}, Speed: {self.speed}, Cost: {self.cost}, "
                f"Isolated: {self.isolated}, Equipment: {self.equipment}, Skill: {self.skill}, "
                f"Capacity: {self.capacity}, Shift Time: {self.s_start} to {self.s_end}, "
                f"Break Time: {self.b_start} to {self.b_end}")

    def to_dict(self):
        hub_value = self.hub.id if isinstance(self.hub, Location) else self.hub
        return {
            "id": self.id,
            "type": self.type,
            "hub": hub_value,
            "speed": self.speed,
            "cost": self.cost,
            "capacity": self.capacity,
            "isolated": self.isolated,
            "equipment": self.equipment,
            "skill": self.skill,
            "s_start": self.s_start,
            "s_end": self.s_end,
            "b_start": self.b_start,
            "b_end": self.b_end
        }

    @classmethod
    def from_json(cls, json_str: str):
        data = json.loads(json_str)
        hub = Location(**data['hub']) if 'hub' in data and data['hub'] else None
        data['hub'] = hub
        return cls(**data)

    @classmethod
    def from_dict(cls, data: dict):
        hub = Location(**data['hub']) if 'hub' in data and data['hub'] else None
        data['hub'] = hub
        return cls(**data)
