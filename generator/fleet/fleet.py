

import json
import logging as log
import random
from generator.fleet.vehicle import Vehicle
from generator.layout.layout import Layout
from typing import Optional


class Fleet:
    def __init__(self,layout=Optional[Layout]):
        
        self.vehicles = []
        self.layout = layout

    def _init_from_file(self, filepath):
        try:
            with open(filepath, 'r') as file:
                data = json.load(file)
                self.vehicles = [Vehicle(**vehicle)  for vehicle_type in data for vehicle in data[vehicle_type]]
                log.debug(f"{len(self.vehicles)} vehicles loaded from file: {filepath}")
        except FileNotFoundError:
            log.error(f"File {filepath} not found.")
            raise FileNotFoundError(f"File {filepath} not found.")
        except json.JSONDecodeError as e:
            log.error(f"File {filepath} is not a valid JSON file.")
            raise json.JSONDecodeError(f"File {filepath} is not a valid JSON file.", e.doc, e.pos)
        
        
    def _init_from_dict(self, data):
        self.vehicles = [Vehicle(**vehicle) for vehicle in data]
        log.debug(f"{len(self.vehicles)} vehicles loaded from dict.")
        
    def generate_fleet(self,config):
        if 'vehicletypes' in config:
            self.generate_vehicles(config['vehicletypes'],config['constraints'])
            self.get_constraints(config['constraints'])
            
        else:
            log.error("No vehicle types found in fleet configuration.")
            raise ValueError("No vehicle types found in fleet configuration.")

        
    def get_constraints(self,config):
        self.configuration ={}
        if 'equipment' in config:
            self.configuration['equipments'] = config['equipment']['equipments']
        if 'skill' in config:
            self.configuration['skills'] = config['skill']['skills']
        if 'isolation' in config:
            self.configuration['isolation'] = True
        
    def generate_vehicles(self, vts, constraints):
        hubs = self.layout.hubs
        num_hubs = len(hubs)

        if num_hubs == 0:
            log.error("No hubs available in the layout.")
            raise ValueError("No hubs available in the layout.")

        vehicle_list = []
        
        # Make sure that every hub gets at least one vehicle
        hub_index = 0
        for vehicle_type, details in vts.items():
            for _ in range(details['count']):
                assigned_hub = hubs[hub_index % num_hubs]  # cyclic assignment to the hubs
                
                vehicle_list.append(
                    Vehicle(
                        id=len(vehicle_list),
                        type=vehicle_type,
                        hub=assigned_hub,
                        speed=details.get('speed', 1),
                        cost=details.get('cost', 1),
                        capacity=details.get('capacity', 1),
                        isolated=constraints.get('isolation', {}).get(vehicle_type),
                        equipment=constraints.get('equipment', {}).get(vehicle_type),
                        skill=constraints.get('skill', {}).get(vehicle_type),
                        s_start=constraints.get('staff', {}).get(vehicle_type, {}).get('s_start'),
                        b_start=constraints.get('staff', {}).get(vehicle_type, {}).get('b_start'),
                        b_end=constraints.get('staff', {}).get(vehicle_type, {}).get('b_end'),
                        s_end=constraints.get('staff', {}).get(vehicle_type, {}).get('s_end')
                    )
                )
                hub_index += 1  # move on to the next hub (cyclically)

        # If vehicles are left over, distribute them randomly among the hubs
        for vehicle in vehicle_list[num_hubs:]:
            vehicle.hub = random.choice(hubs)

        self.vehicles.extend(vehicle_list)
        
        log.debug(f"{len(self.vehicles)} vehicles generated from config successfully, ensuring at least one per hub.")

        
        
    
        
        
    def to_dict(self):
        return [vehicle.to_dict() for vehicle in self.vehicles]
        