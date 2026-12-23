import json
from generator.layout.location import Location
from typing import List, Optional
import logging as log
import random


class Request:
    def __init__(self, 
                 id: int, 
                 origin: Location, 
                 destination: Location, 
                 origin_start: int, 
                 destination_end: int, 
                 time_window_mode: Optional[str] = None,
                 isolated: Optional[bool] = None, 
                 equipment: Optional[List[str]] = None, 
                 priority: Optional[str] = None, 
                 skill: Optional[str] = None, 
                 request_day: Optional[int] = None, 
                 release_time: Optional[int] = None,
                 release_time_mode: Optional[str] = None,
                 gender: Optional[str] = None, 
                 weight: Optional[float] = None, 
                 transport_weights: Optional[str] = None,
                 turn_factor: Optional[float] = None):
        self.id = id
        self.origin = origin
        self.destination = destination
        self.isolated = isolated
        self.equipment = equipment
        self.priority = priority
        self.skill = skill
        self.origin_start = origin_start
        self.destination_end = destination_end
        self.time_window_mode = time_window_mode
        self.request_day = request_day
        self.release_time = release_time
        self.release_time_mode = release_time_mode
        self.gender = gender
        self.weight = weight
        self.transport_weights = transport_weights
        self.turn_factor = turn_factor
        

    def __str__(self):
        origin = self.origin.id if isinstance(self.origin, Location) else self.origin
        destination = self.destination.id if isinstance(self.destination, Location) else self.destination
        return (f"Request(ID: {self.id}, Origin: {origin}, Destination: {destination}, "
                f"Start: {self.origin_start}, End: {self.destination_end}, Time Window Mode: {self.time_window_mode}, "
                f"Isolated: {self.isolated}, Equipment: {self.equipment}, Priority: {self.priority}, Skill: {self.skill}, "
                f"Request Day: {self.request_day}, Request Time: {self.release_time}, Request Time Mode: {self.release_time_mode}, "
                f"Gender: {self.gender}, Weight: {self.weight}, Transportweight: {self.transport_weights}, Turn Factor: {self.turn_factor})")

    def __repr__(self):
        origin = self.origin.id if isinstance(self.origin, Location) else self.origin
        destination = self.destination.id if isinstance(self.destination, Location) else self.destination
        return (f"Request({self.id}, {origin}, {destination}, "
                f"{self.origin_start}, {self.destination_end}, {self.time_window_mode}, "
                f"{self.isolated}, {self.equipment}, {self.priority}, {self.skill}, "
                f"{self.request_day}, {self.release_time}, {self.release_time_mode}, {self.gender}, {self.weight}, {self.transport_weights}, {self.turn_factor})")

    def to_dict(self):
        origin = self.origin.id if isinstance(self.origin, Location) else self.origin
        destination = self.destination.id if isinstance(self.destination, Location) else self.destination
        return {
            "id": self.id,
            "origin": origin,
            "destination": destination,
            "isolated": self.isolated,
            "equipment": self.equipment,
            "priority": self.priority,
            "skill": self.skill,
            "origin_start": self.origin_start,
            "destination_end": self.destination_end,
            "time_window_mode": self.time_window_mode,
            "request_day": self.request_day,
            "release_time": self.release_time,
            "release_time_mode": self.release_time_mode,
            "gender": self.gender,
            "weight": self.weight,
            "transport_weights": self.transport_weights,
            "turn_factor": self.turn_factor
        }

    @classmethod
    def from_json(cls, json_str: str):
        data = json.loads(json_str)
        data['origin'] = Location(**data['origin']) if 'origin' in data and data['origin'] else None
        data['destination'] = Location(**data['destination']) if 'destination' in data and data['destination'] else None
        return cls(**data)

    @classmethod
    def from_dict(cls, data: dict):
        data['origin'] = Location(**data['origin']) if 'origin' in data and data['origin'] else None
        data['destination'] = Location(**data['destination']) if 'destination' in data and data['destination'] else None
        return cls(**data)