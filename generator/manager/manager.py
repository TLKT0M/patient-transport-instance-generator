import random
import json
import numpy as np
from typing import Optional, List
from generator.layout.location import Location
from generator.layout.layout import Layout
from generator.fleet.fleet import Fleet
from generator.manager.request import Request

import logging as log


class Manager:
    def __init__(self, layout: Optional[Layout] = None, fleet: Optional[Fleet] = None):
        self.requests = []
        self.requests_distribution = {}
        self.layout = layout
        self.fleet = fleet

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
            raise json.JSONDecodeError(
                f"File {filepath} is not a valid JSON file: {str(e)}",
                e.doc,
                e.pos
            )

    def _init_from_dict(self, data):
        self.requests = [Request(**request) for request in data]
        self.requests_distribution = np.zeros((len(self.layout._locations), len(self.layout._locations)))
        for loc1 in self.layout._locations:
            for loc2 in self.layout._locations:
                for request in self.requests:
                    if request.origin == loc1.id and request.destination == loc2.id:
                        self.requests_distribution[(loc1.id, loc2.id)] += 1
        log.debug(f"Manager with {len(self.requests)} requests initialized from dict successfully.")

    def generate_requests(self, config):
        """
        Master entry point for generating requests according to the provided config.
        """
        log.debug("Generating requests.")
        self.release_times = []

        # Only proceed if distribution is set to Poisson
        if 'release_time_distribution' in config:
            if config['release_time_distribution'] == 'poission':
                # 1. Initialize ergonomics (if any)
                self._init_ergonomics(config)

                # 2. Generate the times using Poisson
                self.generate_poisson_times(config)

                # 3. Initialize equipment/skill distributions
                self._init_equipment_distribution(config)
                self._init_skill_distribution(config)
                self._init_release_time_distribution(config)
                self._init_time_windows(config)

                # 4. Initialize routes & frequency
                self._initialize_routes(config)

                # 5. Convert times to actual requests
                self._process_request_generation(config)

    def _init_ergonomics(self, data):
        """
        Read ergonomic burden configurations (if any).
        """
        self.ergonomic_burden = data.get("ergonomic_burden", None)
        if self.ergonomic_burden:
            log.debug("Ergonomic burden configuration loaded.")
        else:
            log.debug("No ergonomic burden configuration provided.")
        
        self.ergonomic_burden_distribution = data.get("ergonomic_burden_distribution", None)
        if self.ergonomic_burden_distribution:
            log.debug("Ergonomic burden distribution loaded.")
        else:
            log.debug("No ergonomic burden distribution provided.")

    def _init_equipment_distribution(self, data):
        """
        Initialize or infer equipment distribution.
        """
        if "equipment_distribution" in data:
            self.equipment_distribution = data["equipment_distribution"]
            log.debug("Equipment distribution found in config.")
        else:
            # If not provided, check if the fleet has equipment config
            if "equipments" in self.fleet.configuration:
                equipment_options = list(self.fleet.configuration["equipments"])
                uniform_probability = 1.0 / len(equipment_options)
                self.equipment_distribution = {
                    str(e): uniform_probability for e in equipment_options
                }
                log.debug("No equipment distribution in config; using uniform distribution.")
            else:
                self.equipment_distribution = None
                log.debug("No equipment distribution or fleet equipment found.")

    def _init_skill_distribution(self, data):
        """
        Initialize or infer skill distribution.
        """
        if "skill_distribution" in data:
            self.skill_distribution = data["skill_distribution"]
            log.debug("Skill distribution found in config.")
        else:
            # If not provided, check if the fleet has skill config
            if "skills" in self.fleet.configuration:
                skill_options = list(self.fleet.configuration["skills"])
                uniform_probability = 1.0 / len(skill_options)
                self.skill_distribution = {
                    str(s): uniform_probability for s in skill_options
                }
                log.debug("No skill distribution in config; using uniform distribution.")
            else:
                self.skill_distribution = None
                log.debug("No skill distribution or fleet skills found.")
                
       
    def _init_release_time_distribution(self, data):
        """
        Initialize or infer request time distribution.
        """
        if "release_time" in data:
            release_time = data["release_time"]
            if "release_time_distribution" in release_time:
                self.release_time_distribution = release_time["release_time_distribution"]
                self.adhoc_range = release_time["adhoc"]
                self.perspective_range = release_time["perspective"]
                log.debug("Request time distribution found in config.")
            else:
                self.release_time_distribution = None
            
                log.debug("Request time distribution found in config.")
        else:
            self.release_time_distribution = None
            log.debug("No request time distribution found.")  
            
    def _init_time_windows(self, data):
        """
        Initialize or infer time window distribution.
        """
        if "timewindow" in data:
            timewindow = data["timewindow"]
            if "time_window_ratio" in timewindow:
                self.time_window_ratio = timewindow["time_window_ratio"]
                self.short_range = timewindow["short"]
                self.wide_range = timewindow["wide"]
                log.debug("Time window distribution found in config.")
            else:
                self.time_window_ratio = None
                log.debug("Time window distribution found in config.")
        else:
            self.time_window_ratio = None
            log.debug("No time window distribution found.")
    

    def generate_poisson_times(self, data):
        """
        Decides how the Poisson times are generated, based on the config dictionary:
            - If 'request_count_per_day' is present and 'summary' is used,
            the "day horizon" model is used.
            - If 'requests_per_staff' is present and 'period' is used,
            the "period horizon" model is used.
            - Otherwise, an error is raised.
        """
        # Default fallback: treat time_horizon as summary if nothing else is specified
        time_horizon = data.get(
            'time_horizon',
            {'summary': {'start': 0, 'end': 1440, 'days': 1}}
        )

        # If the user has already defined a lambda value, use it directly
        user_defined_lambda = data.get('lambda', None)

        # ========================
        # Scenario 1: "requests_per_staff" with "period"
        # ========================
        if 'requests_per_staff' in data and 'period' in time_horizon:
            period_info = time_horizon['period']
            count = period_info.get('count', 1)   # number of periods
            length = period_info.get('length', 60)  # length of one period in minutes

            # total time in minutes
            total_time = count * length

            # Total number of requests = requests_per_staff * number of vehicles (staff members)
            # (If the staff count follows a different rule, adapt this line.)
            staff_count = len(self.fleet.vehicles)  # or len(self.fleet.staff), depending on the implementation
            total_requests = data['requests_per_staff'] * staff_count

            # compute lambda_ accordingly
            if user_defined_lambda is not None:
                lambda_ = user_defined_lambda
            else:
                lambda_ = total_requests / float(total_time)

            # Generate an array with one entry per minute that gives the number of arriving requests
            day_requests = np.random.poisson(lambda_, total_time)
            # From here on, only a single "day" structure is kept; adapt this
            # if several periodic days are needed
            self.release_times.append(day_requests)

        # ========================
        # Scenario 2: "request_count_per_day" with "summary"
        # ========================
        elif 'request_count_per_day' in data and 'summary' in time_horizon:
            summary = time_horizon['summary']
            days = summary.get('days', 1)
            start = summary.get('start', 0)
            end = summary.get('end', 1440)

            # length of the interval [start, end] in minutes
            time_window = end - start

            # if 'lambda' is set manually
            if user_defined_lambda is not None:
                lambda_ = user_defined_lambda
            else:
                # request_count_per_day refers to the interval time_window (in minutes)
                request_count = data['request_count_per_day']
                lambda_ = request_count / float(time_window)

            # generate a separate request array for each day in 'days'
            for _ in range(days):
                partial_day = np.zeros(24 * 60, dtype=int)
                # fill the interval [start, end] with Poisson random numbers
                partial_day[start:end] = np.random.poisson(lambda_, time_window)
                self.release_times.append(partial_day)

        else:
            # fallback or error if the configuration is not recognized
            log.error(
                "Unsupported Poisson generation config. "
                "Provide either 'requests_per_staff' with 'period', "
                "or 'request_count_per_day' with 'summary'."
            )
            raise ValueError("Invalid Poisson config for request generation.")


    def _get_frequency_info(self, data):
        frequency = data.get('frequency', {})
        if 'detailed' in frequency:
            self.freq_mode = 'detailed'
            return frequency['detailed']
        if 'summary' in frequency:
            self.freq_mode = 'summary'
            return frequency['summary']
        self.freq_mode = 'normal'
        return None

    def _initialize_routes(self, data):
        """
        Prepare the routes (all possible origin-destination pairs) and
        figure out which frequency mode to use (detailed, summary, normal).
        """
        # Create a list of (origin_id, destination_id) pairs
        self.routes = [
            (from_id.id, to_id.id)
            for from_id in self.layout._locations
            for to_id in self.layout._locations
        ]
        self.frequency = self._get_frequency_info(data)

        if self.freq_mode == 'detailed':
            # Expecting 'frequency' to be a matrix of frequencies in percentages
            flattened = [freq for sublist in self.frequency for freq in sublist]
            self.frequency = np.divide(flattened, 100)
            log.debug("Frequency matrix (detailed) initialized.")

        elif self.freq_mode == 'normal':
            # Default uniform distribution
            self.frequency = np.divide(
                np.ones(len(self.routes)),
                len(self.routes)
            )
            log.debug("Frequency matrix (normal/uniform) initialized.")

        elif self.freq_mode == 'summary':
            # frequency is presumably a dictionary keyed by location types
            # e.g. frequency[from_type][to_type] = percentage
            # We'll gather them in a route-wise list
            freq_list = []
            for _from in self.layout._locations:
                for _to in self.layout._locations:
                    from_type = _from.type
                    to_type = _to.type
                    freq_val = self.frequency[from_type][to_type]
                    freq_list.append(freq_val)
            self.frequency = np.divide(freq_list, 100)
            log.debug("Frequency matrix (summary) initialized.")

    def _process_request_generation(self, data):
        """
        Go through each day's array of minute-based request counts
        and generate the actual `Request` objects from them.
        """
        # Distributions for isolation/priority
        isolation_distribution = data.get('isolation_distribution', {'0': 1, '1': 0})
        priority_distribution = data.get('priority_distribution', {'0': 1})

        for i, day_requests in enumerate(self.release_times):
            self._generate_daily_requests(day_requests, i, isolation_distribution, priority_distribution)

    def _generate_daily_requests(self, day_requests, day_index, isolation_distribution, priority_distribution):
        """
        For a single day’s minute-based request data, create the individual `Request` objects.
        """
        num_requests = int(np.sum(day_requests))
        # Choose routes according to frequency
        req_routes = random.choices(self.routes, weights=self.frequency, k=num_requests)

        # Isolation flags
        isolation_list = np.random.choice(
            [True, False],
            size=num_requests,
            p=[isolation_distribution.get('1', 0), isolation_distribution.get('0', 1)]
        )
        # Priorities
        priority_keys = list(priority_distribution.keys())
        priority_probs = [priority_distribution[key] for key in priority_keys]
        priority_list = np.random.choice(
            priority_keys,
            size=num_requests,
            p=priority_probs
        )

        # Equipments
        equipment_list = self._generate_equipment_list(num_requests)

        # Times (expand each minute count to multiple requests)
        release_times = [
            minute for minute, count in enumerate(day_requests)
            for _ in range(count)
        ]
        
        earliest_times,gt = self._generate_release_times(release_times)
        latestet_times,time_windows = self._generate_time_windows(earliest_times)
        # The day index for each request
        request_days = [day_index] * num_requests

        # Skills
        skill_list = self._generate_skill_list(num_requests)

        # If we have ergonomic distributions for gender/transport mode
        if self.ergonomic_burden_distribution is not None:
            gender_choices = list(self.ergonomic_burden_distribution.get("gender_distribution", {}).keys())
            gender_probs = [self.ergonomic_burden_distribution["gender_distribution"][g] for g in gender_choices]
            selected_genders = np.random.choice(gender_choices, size=num_requests, p=gender_probs)

            tw_choices = list(self.ergonomic_burden_distribution.get("transport_weights_distribution", {}).keys())
            tw_probs = [self.ergonomic_burden_distribution["transport_weights_distribution"][tw] for tw in tw_choices]
            selected_transport_weights = np.random.choice(tw_choices, size=num_requests, p=tw_probs)
        else:
            # Defaults if nothing is configured
            selected_genders = np.array(["male"] * num_requests)
            selected_transport_weights = np.array(["wheelchair"] * num_requests)
        turn_factors = self._generate_turn_factors(num_requests)
        # Now create each Request object
        for route, isolated, skill, priority, eq_list, request_day, release_time,early,g,late,tw, gender, transport_weight, turn_factor in zip(
            req_routes,
            isolation_list,
            skill_list,
            priority_list,
            equipment_list,
            request_days,
            release_times,
            earliest_times,
            gt,
            latestet_times,
            time_windows,
            selected_genders,
            selected_transport_weights,
            turn_factors
        ):
            gender_value, weight, transport_weight = self._calculate_ergonomic_burden(eq_list, gender, transport_weight)
            self._create_request(
                route, isolated, skill, priority,
                eq_list, release_time,early,g,late,tw, request_day,
                gender_value, weight, transport_weight,turn_factor
            )

    def _generate_equipment_list(self, request_count):
        """
        Generate a random list of equipment (list of strings) per request based on predefined probabilities.
        """
        if self.equipment_distribution is None:
            return [None] * request_count
        
        equipment_choices = list(self.equipment_distribution.keys())
        equipment_probs = [self.equipment_distribution[e] for e in equipment_choices]
        
        # Initialize one presence array per equipment type
        equipment_presence = {
            equipment: np.random.rand(request_count) < prob
            for equipment, prob in zip(equipment_choices, equipment_probs)
        }
        
        # Aggregate the arrays to obtain the assigned equipment of each request
        equipment_list = []
        for i in range(request_count):
            assigned_equipment = [equipment for equipment, presence in equipment_presence.items() if presence[i]]
            equipment_list.append(assigned_equipment if assigned_equipment else [])
        
        return equipment_list

    def _generate_skill_list(self, request_count):
        """
        Generate a random skill per request (or None if not configured).
        """
        if self.skill_distribution is None:
            return [None] * request_count

        skill_choices = list(self.skill_distribution.keys())
        skill_probs = [self.skill_distribution[s] for s in skill_choices]
        return np.random.choice(skill_choices, size=request_count, p=skill_probs)

    def _calculate_ergonomic_burden(self, equipment, gender, transport_weights):
        """
        Calculates ergonomic parameters given the chosen equipment,
        user gender, and transport weight.
        Returns (gender, weight, transport_weights).
        """
        if self.ergonomic_burden is None:
            return None, None, None

        # Retrieve gender-based weight distribution
        gender_info = self.ergonomic_burden.get("gender_weights", {}).get(gender, {})
        mean_weight = gender_info.get("weight", 70)
        std_dev = gender_info.get("std_dev", 5)
        sampled_weight = np.random.normal(mean_weight, std_dev)

        # Transport weight factor (not strictly used, but you could incorporate it in cost)
        tw_factor = self.ergonomic_burden.get("transport_weights", {}).get(transport_weights, 1.0)

        # Equipment factors: you could also multiply them in if you need a combined effect
        eq_factors = []
        if equipment:
            for eq in equipment:
                eq_factors.append(self.ergonomic_burden.get("equipment_factors", {}).get(eq, 1.0))
        avg_eq_factor = np.mean(eq_factors) if eq_factors else 1.0

        return gender, sampled_weight, transport_weights

    def _generate_release_times(self, release_time):
        """
        Generates a list of request times by adding a lead time to each release time;
        the lead time range depends on the split between ad-hoc and prospective requests.
        """


        generated_times = []
        gt = []
        
        for release_time in release_time:
            # Decide between ad-hoc and prospective based on the probability
            is_adhoc = np.random.choice(["adhoc", "perspective"], p=[self.release_time_distribution["adhoc"], self.release_time_distribution["perspective"]])

            # Draw a random lead time from the matching range
            if is_adhoc == "adhoc":
                gt.append("adhoc")
                delay = random.randint(self.adhoc_range["min"], self.adhoc_range["max"])
            else:
                gt.append("perspective")
                delay = random.randint(self.perspective_range["min"], self.perspective_range["max"])
            
            # Add the lead time to the release time
            generated_times.append(release_time + delay)
        
        return generated_times,gt
    
    def _generate_time_windows(self, release_time):
        """
        Generates a list of time windows for the requests based on the distribution
        of 'short' and 'wide' time windows.
        """

        generate_tw = []
        tw=[]
        for release_time in release_time:
            # Decide between a short and a wide time window based on the probability
            is_short = np.random.choice(["short", "wide"], p=[self.time_window_ratio["short"], self.time_window_ratio["wide"]])

            # Draw a random slack from the matching range
            if is_short == "short":
                tw.append("short")
                delay = random.randint(self.short_range["min"], self.short_range["max"])
            else:
                tw.append("wide")
                delay = random.randint(self.wide_range["min"], self.wide_range["max"])
            
            # Store the slack; _create_request adds it to the earliest delivery time
            generate_tw.append(delay)
        return generate_tw,tw
            
    def _generate_turn_factors(self, request_count):
        """
        Generate random turn factors based on normal distribution from config.
        Values are rounded to integers.
        """
        if self.ergonomic_burden is None or "turn_factors" not in self.ergonomic_burden:
            return [None] * request_count

        turn_factor_info = self.ergonomic_burden.get("turn_factors", {})
        mean_factor = turn_factor_info.get("factor", 150.0)
        std_dev = turn_factor_info.get("std_dev", 28.86)
        
        # Generate normally distributed turn factors and round to integer
        turn_factors = np.random.normal(mean_factor, std_dev, request_count)
        return [int(round(factor)) for factor in turn_factors]

    def _create_request(
        self, route, isolated, skill, priority,
        equipment_key, release_time,early,gt,late,tw, request_day,
        gender, weight, transport_weights, turn_factor
    ):
        """
        Create a Request object. In this example, we add random offsets
        to the times. You can adapt or remove as needed.
        """
        origin_id, destination_id = route
        
        # Some random times around the minute
        origin_start = early
        travel_time = self.layout.distances[origin_id][destination_id]
        destination_end = origin_start + travel_time + late

        req = Request(
            id=len(self.requests),
            origin=self.layout._locations[origin_id],
            destination=self.layout._locations[destination_id],
            origin_start=origin_start,
            destination_end=destination_end,
            time_window_mode=tw,
            isolated=isolated,
            priority=priority,
            skill=skill,
            equipment=equipment_key,
            request_day=request_day,
            release_time=release_time,
            release_time_mode=gt,
            gender=gender,
            weight=round(weight,2),
            transport_weights=transport_weights,
            turn_factor=turn_factor
        )
        self.requests.append(req)

    def to_dict(self):
        """
        Convert the Manager's requests to a dictionary for serialization.
        """
        return {
            "requests": [request.to_dict() for request in self.requests]
        }
