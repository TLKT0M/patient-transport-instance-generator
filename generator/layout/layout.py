from generator.layout.location import Location
from collections import defaultdict
import json
import logging as log
import random
import math

import logging as log
import random


class Layout:
    def __init__(self):
        self.locations = []
        self.distances = []
        self.location_distribution = {}
        self.hubs = []
        self._locations = []

    def _init_from_file(self, filepath):
        try:
            with open(filepath, 'r') as file:
                data = json.load(file)
            self._init_from_dict(data)
        except FileNotFoundError:
            log.error(f"File {filepath} not found.")
            raise FileNotFoundError(f"File {filepath} not found.")
        except json.JSONDecodeError as e:
            log.error(f"File {filepath} is not a valid JSON file: {str(e)}")
            raise json.JSONDecodeError(f"File {filepath} is not a valid JSON file: {str(e)}", e.doc, e.pos)

    def _init_from_dict(self, data):
        self.locations = [Location(**location) for location in data['locations']]
        self.hubs = [location for location in self.locations if location.type == 'hub']
        self._locations = [location for location in self.locations if location.type != 'hub']
        self.distances = self._calculate_distances()
        self.location_distribution = self._get_pre_defined_locations_measurements()
        log.debug(f"Layout with {len(self.locations)} locations initialized from dict successfully.")
        
        
    def generate_locations(self,config):
        self.location_distribution = config['location_distribution']
        self.dimensions = config['dimensions']
        self.locations = []
        id = 0
        for type, count in self.location_distribution.items():
            for i in range(count):
                self.locations.append(
                    Location(
                        id=id, type=type, 
                        x=random.randint(self.dimensions['x']['min'], self.dimensions['x']['max']),
                        y=random.randint(self.dimensions['y']['min'], self.dimensions['y']['max']),
                        z=random.randint(self.dimensions['z']['min'], self.dimensions['z']['max'])
                    )
                )
                id += 1
        log.debug(f"Layout with {len(self.locations)} locations generated from config successfully.")
        self.distances = self._calculate_distances()
        self.hubs = [location for location in self.locations if location.type == 'hub']
        self._locations = [location for location in self.locations if location.type != 'hub']
        
    def _calculate_distances(self):
        distances = [[0 for _ in range(len(self.locations))] for _ in range(len(self.locations))]
        for i in range(len(self.locations)):
            for j in range(i + 1, len(self.locations)):
                distances[i][j] = math.ceil((abs(self.locations[i].x - self.locations[j].x) + 
                                  abs(self.locations[i].y - self.locations[j].y) + 
                                  abs(self.locations[i].z - self.locations[j].z))*0.2 )
                distances[j][i] = distances[i][j]
        log.debug("Manhatten distances matrix generated successfully.")
        return distances
    
    def _get_pre_defined_locations_measurements(self):
        try:
            max_x = max_y = max_z = float('-inf')
            min_x = min_y = min_z = float('inf')
            type_count = defaultdict(int)

            for location in self.locations:
                max_x = max(max_x, location.x)
                max_y = max(max_y, location.y)
                max_z = max(max_z, location.z)
                min_x = min(min_x, location.x)
                min_y = min(min_y, location.y)
                min_z = min(min_z, location.z)
                type_count[location.type] += 1
            log.debug(f"Pre-defined locations' measurements calculated successfully.")
            return {
                'x': {'max': max_x, 'min': min_x},
                'y': {'max': max_y, 'min': min_y},
                'z': {'max': max_z, 'min': min_z}
            }, dict(type_count)
        except Exception as e:
            log.error(f"Error calculating pre-defined locations' measurements: {str(e)}")
            raise
        
    def to_dict(self):
        # The method is simple and straightforward; error handling might not be necessary here.
        return {
            "locations": [location.to_dict() for location in self.locations],
            "distances": self.distances
        }
        