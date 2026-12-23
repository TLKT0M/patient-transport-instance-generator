import os
import json
import logging as log
import numpy as np

from generator.layout.layout import Layout
from generator.layout.location import Location
from generator.fleet.fleet import Fleet
from generator.fleet.vehicle import Vehicle
from generator.manager.manager import Manager
from generator.manager.request import Request
from os import listdir, makedirs
from os.path import isfile, join


class CustomJSONEncoder(json.JSONEncoder):
    """
    Encoder that converts NumPy data types into native
    Python data types during the JSON dump.
    """
    def default(self, obj):
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        return super().default(obj)


class Generator:
    def __init__(self, configs_file, instances_dict, inst_per_config=1):
        """
        :param configs_file: path to config.json,
               e.g. "data/experiment_1/config/config.json"
        :param instances_dict: folder into which the instances are written,
               e.g. "data/experiment_1/instances"
        :param inst_per_config: number of instances to generate
        """
        self.instances_dict = instances_dict
        self.instances_list = []
        log.info(f"Generating instances from {configs_file}")
        for i in range(inst_per_config):
            # Logging only: append "_i.json" to show
            # which instance is being built
            file_instance = f"{configs_file}_{i}.json"
            log.info(f"Generating instance #{i} for {configs_file}")

            # Read the data from config.json
            self._init_from_file(filepath=configs_file)
            # Save the instance as JSON
            self.instances_list.append(self.save_instance(configs_file, i))
        
    def _return_instances(self):
        return self.instances_list

    def _init_from_file(self, filepath):
        """
        Loads the JSON file and builds layout, fleet, and requests.
        """
        try:
            with open(filepath, 'r') as file:
                data = json.load(file)
                self.get_layout(data)
                self.get_fleet(data)
                self.get_requests(data)
        except FileNotFoundError:
            log.error(f"File {filepath} not found.")
            raise FileNotFoundError(f"File {filepath} not found.")
        except json.JSONDecodeError as e:
            log.error(f"File {filepath} is not a valid JSON file.")
            raise json.JSONDecodeError(
                f"File {filepath} is not a valid JSON file.",
                e.doc,
                e.pos
            )

    def get_layout(self, data):
        """
        Creates a Layout object from the config data.
        """
        self.layout = Layout()
        if 'file' in data['layout']:
            # Load the layout from an external file
            self.layout._init_from_file(filepath=data['layout']['file'])
        else:
            # Or generate the layout directly
            self.layout.generate_locations(config=data['layout'])

    def get_fleet(self, data):
        """
        Creates the Fleet object (vehicles) from the config data.
        """
        self.fleet = Fleet(layout=self.layout)
        if 'file' in data['fleet']:
            # Fleet from an external file
            self.fleet._init_from_file(filepath=data['fleet']['file'])
            self.fleet.get_constraints(data['fleet']['constraints'])
        else:
            # Or generate the fleet
            self.fleet.generate_fleet(config=data['fleet'])

    def get_requests(self, data):
        """
        Creates the requests via the Manager from the config data.
        """
        self.manager = Manager(layout=self.layout, fleet=self.fleet)
        if 'file' in data['requests']:
            # Requests from an external file
            self.manager._init_from_file(filepath=data['requests']['file'])
            
        else:
            # Or generate the requests
            self.manager.generate_requests(config=data['requests'])
            print(f"Generated {len(self.manager.requests)} requests.")

    def save_instance(self, config_path, i):
        """
        Saves the generated instance as JSON, e.g.:
        data/experiment_1/instances/ex_1_instance_1.json
        data/experiment_1/instances/ex_1_instance_2.json
        and so on.
        """

        # 1) Prepare the instance data as a dict
        instance = {
            "layout": self.layout.to_dict(),
            "fleet": [vehicle.to_dict() for vehicle in self.fleet.vehicles],
            "requests": [request.to_dict() for request in self.manager.requests]
        }

        # 2) Get the folder name from 'config_path'.
        #    Example: config_path = "data/experiment_1/config/config.json"
        #    splitted[-3] = "experiment_1"
        splitted = config_path.split("/")
        if len(splitted) < 3:
            # Adapt this if the path has a different structure
            # or on Windows (backslashes)!
            raise ValueError("config_path seems to have an unusual format.")

        experiment_folder = splitted[-3]  # "experiment_1"
        # Remove the prefix "experiment_" to keep only the ID
        experiment_id = experiment_folder.replace("experiment_", "")  # "1"

        # i is 0-based, the file names are 1-based -> +1
        instance_index = i + 1

        # 3) Build the instance file name
        filename = f"ex_{experiment_id}_instance_{instance_index}.json"

        # 4) Full path
        file_path = os.path.join(self.instances_dict, filename)

        # 5) Write the JSON file
        with open(file_path, 'w') as file_obj:
            json.dump(instance, file_obj, cls=CustomJSONEncoder, indent=4)

        log.info(f"Instance saved to {file_path}")
        return file_path
