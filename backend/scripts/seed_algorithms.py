"""
Seed script to populate the algorithm_definitions table with built-in algorithms.

Usage:
    cd backend
    python -m scripts.seed_algorithms
"""

import asyncio
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.base import Base
from app.models.algorithm import AlgorithmDefinition

import app.models  # noqa: F401

ALGORITHMS = [
    # ── Safety & PPE ──
    {"code": "safety_helmet", "name": "Safety Helmet Recognition", "category": "safety_ppe", "model_type": "yolov8", "icon": "hard_hat", "description": "Detect safety helmets, baseball caps, and beanies on workers", "supported_events": ["no_helmet_detected"], "default_config": {"confidence": 0.6}},
    {"code": "reflective_vest", "name": "Safety Attire - Reflective Vest", "category": "safety_ppe", "model_type": "yolov8", "icon": "checkroom", "description": "Detect reflective safety vests on workers", "supported_events": ["no_vest_detected"], "default_config": {"confidence": 0.6}},
    {"code": "workwear", "name": "Safety Attire - Workwear", "category": "safety_ppe", "model_type": "yolov8", "icon": "dry_cleaning", "description": "Detect proper workwear compliance", "supported_events": ["no_workwear_detected"], "default_config": {"confidence": 0.6}},
    {"code": "insulating_gloves", "name": "Safety Attire - Insulating Gloves", "category": "safety_ppe", "model_type": "yolov8", "icon": "front_hand", "description": "Detect insulating gloves on electrical workers", "supported_events": ["no_gloves_detected"], "default_config": {"confidence": 0.5}},
    {"code": "insulating_boots", "name": "Safety Attire - Insulating Boots", "category": "safety_ppe", "model_type": "yolov8", "icon": "do_not_step", "description": "Detect insulating boots on electrical workers", "supported_events": ["no_boots_detected"], "default_config": {"confidence": 0.5}},
    {"code": "safety_harness", "name": "High-altitude Safety Harness", "category": "safety_ppe", "model_type": "yolov8", "icon": "accessibility", "description": "Detect safety harness for high-altitude work", "supported_events": ["no_harness_detected"], "default_config": {"confidence": 0.5}},
    {"code": "goggles_faceshield", "name": "No Goggles/Face Shield", "category": "safety_ppe", "model_type": "yolov8", "icon": "visibility", "description": "Detect missing goggles or face shields", "supported_events": ["no_goggles_detected"], "default_config": {"confidence": 0.5}},
    {"code": "anti_toxic_mask", "name": "Anti-toxic Mask Recognition", "category": "safety_ppe", "model_type": "yolov8", "icon": "masks", "description": "Detect anti-toxic masks on workers in hazardous environments", "supported_events": ["no_toxic_mask_detected"], "default_config": {"confidence": 0.5}},
    {"code": "work_cap", "name": "Work Cap Recognition", "category": "safety_ppe", "model_type": "yolov8", "icon": "school", "description": "Detect work caps in food processing or cleanroom environments", "supported_events": ["no_work_cap_detected"], "default_config": {"confidence": 0.5}},
    {"code": "no_self_rescuer", "name": "No Self-rescuer Recognition", "category": "safety_ppe", "model_type": "yolov8", "icon": "health_and_safety", "description": "Detect missing self-rescuer device on mining personnel", "supported_events": ["no_self_rescuer_detected"], "default_config": {"confidence": 0.5}},
    {"code": "exposed_skin", "name": "Exposed Skin Detection", "category": "safety_ppe", "model_type": "yolov8", "icon": "person", "description": "Detect exposed skin in hazardous environments", "supported_events": ["exposed_skin_detected"], "default_config": {"confidence": 0.5}},
    {"code": "mask_recognition", "name": "Mask Recognition", "category": "safety_ppe", "model_type": "yolov8", "icon": "masks", "description": "Detect face masks for health compliance", "supported_events": ["no_mask_detected"], "default_config": {"confidence": 0.6}},
    {"code": "chef_hat", "name": "Chef Hat Recognition", "category": "safety_ppe", "model_type": "yolov8", "icon": "restaurant", "description": "Detect chef hats in kitchen environments", "supported_events": ["no_chef_hat_detected"], "default_config": {"confidence": 0.5}},
    {"code": "black_safety_helmet", "name": "Safety Attire - Black Safety Helmet", "category": "safety_ppe", "model_type": "yolov8", "icon": "hard_hat", "description": "Detect black safety helmets in mining environments", "supported_events": ["no_black_helmet_detected"], "default_config": {"confidence": 0.6}},

    # ── Fire & Hazard ──
    {"code": "fire_alarm", "name": "Fire Alarm", "category": "fire_hazard", "model_type": "yolov8", "icon": "local_fire_department", "description": "Detect fire and flames in real-time", "supported_events": ["fire_detected"], "default_config": {"confidence": 0.4, "interval_frames": 15}},
    {"code": "smoke_alarm", "name": "Smoke Alarm", "category": "fire_hazard", "model_type": "yolov8", "icon": "cloud", "description": "Detect smoke for early fire warning", "supported_events": ["smoke_detected"], "default_config": {"confidence": 0.4, "interval_frames": 15}},
    {"code": "oil_leak_outdoor", "name": "Outdoor Oil Leak", "category": "fire_hazard", "model_type": "yolov8", "icon": "oil_barrel", "description": "Detect petroleum oil leaks in outdoor environments", "supported_events": ["oil_leak_detected"], "default_config": {"confidence": 0.5}},
    {"code": "oil_leak_indoor", "name": "Indoor Oil Leak", "category": "fire_hazard", "model_type": "yolov8", "icon": "oil_barrel", "description": "Detect petroleum oil leaks in indoor environments", "supported_events": ["oil_leak_detected"], "default_config": {"confidence": 0.5}},
    {"code": "gas_cylinder_toppling", "name": "Gas Cylinder Toppling", "category": "fire_hazard", "model_type": "yolov8", "icon": "propane_tank", "description": "Detect toppled gas cylinders", "supported_events": ["gas_cylinder_toppled"], "default_config": {"confidence": 0.5}},
    {"code": "gas_cylinder_detection", "name": "Gas Cylinder Detection", "category": "fire_hazard", "model_type": "yolov8", "icon": "propane_tank", "description": "Detect presence of gas cylinders", "supported_events": ["gas_cylinder_detected"], "default_config": {"confidence": 0.5}},
    {"code": "fire_extinguisher_check", "name": "Fire Extinguisher Placement", "category": "fire_hazard", "model_type": "yolov8", "icon": "fire_extinguisher", "description": "Verify fire extinguisher is properly placed", "supported_events": ["fire_extinguisher_missing"], "default_config": {"confidence": 0.5}},
    {"code": "garbage_burning", "name": "Garbage Burning Detection", "category": "fire_hazard", "model_type": "yolov8", "icon": "delete", "description": "Detect garbage burning incidents", "supported_events": ["garbage_burning_detected"], "default_config": {"confidence": 0.4}},

    # ── Intrusion & Security ──
    {"code": "fence_crossing", "name": "Fence Crossing", "category": "intrusion_security", "model_type": "yolov8", "icon": "fence", "description": "Detect people climbing or crossing fences", "supported_events": ["fence_crossing_detected"], "default_config": {"confidence": 0.5}},
    {"code": "pedestrian_intrusion", "name": "Pedestrian Intrusion", "category": "intrusion_security", "model_type": "yolov8", "icon": "directions_walk", "description": "Detect unauthorized pedestrian entry in restricted areas", "supported_events": ["pedestrian_intrusion_detected"], "default_config": {"confidence": 0.5}},
    {"code": "vehicle_intrusion", "name": "Vehicle Area Intrusion", "category": "intrusion_security", "model_type": "yolov8", "icon": "directions_car", "description": "Detect unauthorized vehicle entry", "supported_events": ["vehicle_intrusion_detected"], "default_config": {"confidence": 0.5}},
    {"code": "livestock_intrusion", "name": "Livestock Intrusion Detection", "category": "intrusion_security", "model_type": "yolov8", "icon": "pets", "description": "Detect animals intruding in restricted areas", "supported_events": ["livestock_intrusion_detected"], "default_config": {"confidence": 0.5}},
    {"code": "non_staff_intrusion", "name": "Non-staff Intrusion Detection", "category": "intrusion_security", "model_type": "yolov8", "icon": "person_off", "description": "Detect unauthorized personnel in staff-only areas", "supported_events": ["non_staff_intrusion_detected"], "default_config": {"confidence": 0.5}},
    {"code": "crane_load_intrusion", "name": "Personnel Under Crane Load", "category": "intrusion_security", "model_type": "yolov8", "icon": "construction", "description": "Detect personnel standing under crane loads", "supported_events": ["crane_intrusion_detected"], "default_config": {"confidence": 0.5}},

    # ── Behavior Analysis ──
    {"code": "fall_detection", "name": "Fall Detection", "category": "behavior_analysis", "model_type": "yolov8_pose", "icon": "accessibility_new", "description": "Detect person falling using pose estimation", "supported_events": ["fall_detected"], "default_config": {"confidence": 0.5}},
    {"code": "smoking", "name": "Smoking Detection", "category": "behavior_analysis", "model_type": "yolov8", "icon": "smoking_rooms", "description": "Detect smoking in prohibited areas", "supported_events": ["smoking_detected"], "default_config": {"confidence": 0.5}},
    {"code": "phone_call", "name": "Phone Call Detection", "category": "behavior_analysis", "model_type": "yolov8", "icon": "phone_in_talk", "description": "Detect phone usage in restricted areas", "supported_events": ["phone_call_detected"], "default_config": {"confidence": 0.5}},
    {"code": "mobile_phone_usage", "name": "Mobile Phone Usage", "category": "behavior_analysis", "model_type": "yolov8", "icon": "smartphone", "description": "Detect mobile phone usage while working", "supported_events": ["phone_usage_detected"], "default_config": {"confidence": 0.5}},
    {"code": "sleeping_on_duty", "name": "Personnel Sleeping on Duty", "category": "behavior_analysis", "model_type": "yolov8_pose", "icon": "hotel", "description": "Detect sleeping personnel during work hours", "supported_events": ["sleeping_detected"], "default_config": {"confidence": 0.5}},
    {"code": "absence_from_post", "name": "Personnel Absence from Post", "category": "behavior_analysis", "model_type": "custom_logic", "icon": "person_search", "description": "Detect when designated post is unmanned using geofencing", "supported_events": ["absence_detected"], "default_config": {"confidence": 0.5, "check_interval_seconds": 60}},
    {"code": "physical_conflict", "name": "Physical Conflict Recognition", "category": "behavior_analysis", "model_type": "yolov8_pose", "icon": "sports_mma", "description": "Detect physical altercations between people", "supported_events": ["conflict_detected"], "default_config": {"confidence": 0.5}},
    {"code": "loitering", "name": "Loitering Detection", "category": "behavior_analysis", "model_type": "custom_logic", "icon": "timer", "description": "Detect prolonged presence in a specific area", "supported_events": ["loitering_detected"], "default_config": {"confidence": 0.5, "min_seconds": 10, "labels": ["person"], "polygon": []}, "config_schema": {"type": "object", "title": "Loitering settings", "properties": {"min_seconds": {"type": "number", "title": "Minimum dwell time (seconds)", "minimum": 1, "default": 10}, "labels": {"type": "array", "title": "Tracked labels", "items": {"type": "string"}, "default": ["person"]}, "polygon": {"type": "array", "title": "Zone polygon", "description": "List of [x, y] pixel points (>= 3).", "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}}}, "required": ["polygon"]}},
    {"code": "prolonged_phone", "name": "Prolonged Mobile Phone Usage", "category": "behavior_analysis", "model_type": "yolov8", "icon": "phone_android", "description": "Alert when phone usage exceeds time threshold", "supported_events": ["prolonged_phone_detected"], "default_config": {"confidence": 0.5, "duration_seconds": 60}},
    {"code": "prolonged_stillness", "name": "Underground Prolonged Stillness", "category": "behavior_analysis", "model_type": "custom_logic", "icon": "accessibility", "description": "Detect prolonged stillness of underground personnel", "supported_events": ["stillness_detected"], "default_config": {"duration_seconds": 120}},
    {"code": "escalator_reverse", "name": "Escalator Reverse Movement", "category": "behavior_analysis", "model_type": "custom_logic", "icon": "escalator", "description": "Detect people moving in wrong direction on escalator", "supported_events": ["escalator_reverse_detected"], "default_config": {"confidence": 0.5}},

    # ── Crowd & Counting ──
    {"code": "people_counting", "name": "Personnel Counting", "category": "crowd_counting", "model_type": "custom_logic", "icon": "groups", "description": "Count people crossing a virtual line", "supported_events": ["count_updated"], "default_config": {"confidence": 0.5}},
    {"code": "crowd_gathering", "name": "Crowd Gathering Detection", "category": "crowd_counting", "model_type": "yolov8", "icon": "group", "description": "Detect unusual crowd gathering", "supported_events": ["crowd_detected"], "default_config": {"confidence": 0.5, "min_people": 5}},
    {"code": "crowd_density", "name": "Crowd Density Estimation", "category": "crowd_counting", "model_type": "yolov8", "icon": "density_medium", "description": "Estimate crowd density in high-speed scenarios", "supported_events": ["high_density_detected"], "default_config": {"confidence": 0.5}},
    {"code": "people_count_change", "name": "People Count Change Recognition", "category": "crowd_counting", "model_type": "custom_logic", "icon": "swap_vert", "description": "Detect significant changes in people count", "supported_events": ["count_change_detected"], "default_config": {"threshold": 5}},
    {"code": "area_vehicle_counting", "name": "Area Vehicle Counting", "category": "crowd_counting", "model_type": "yolov8", "icon": "local_parking", "description": "Count vehicles in a defined area", "supported_events": ["vehicle_count_updated"], "default_config": {"confidence": 0.5}},
    {"code": "training_gathering", "name": "Training/Gathering Detection", "category": "crowd_counting", "model_type": "yolov8", "icon": "school", "description": "Detect organized training or gathering activities", "supported_events": ["gathering_detected"], "default_config": {"min_people": 10}},

    # ── Vehicle & Traffic ──
    {"code": "illegal_parking", "name": "Illegal Parking", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "local_parking", "description": "Detect illegally parked vehicles", "supported_events": ["illegal_parking_detected"], "default_config": {"confidence": 0.5, "duration_seconds": 60}},
    {"code": "license_plate", "name": "License Plate Recognition", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "badge", "description": "Recognize vehicle license plates", "supported_events": ["plate_recognized"], "default_config": {"confidence": 0.6}},
    {"code": "red_light_running", "name": "Red Light Running", "category": "vehicle_traffic", "model_type": "custom_logic", "icon": "traffic", "description": "Detect vehicles running red lights", "supported_events": ["red_light_violation"], "default_config": {"confidence": 0.5}},
    {"code": "vehicle_brand", "name": "Vehicle Brand Recognition", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "directions_car", "description": "Recognize vehicle brands and models", "supported_events": ["vehicle_identified"], "default_config": {"confidence": 0.5}},
    {"code": "vehicle_orientation", "name": "Vehicle Orientation Recognition", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "explore", "description": "Determine vehicle facing direction", "supported_events": ["orientation_detected"], "default_config": {"confidence": 0.5}},
    {"code": "non_motor_parking", "name": "Non-motor Vehicle Illegal Parking", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "two_wheeler", "description": "Detect illegally parked non-motor vehicles", "supported_events": ["non_motor_parking_detected"], "default_config": {"confidence": 0.5}},
    {"code": "fire_lane_blockage", "name": "Fire Lane Blockage", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "block", "description": "Detect vehicles blocking fire lanes", "supported_events": ["fire_lane_blocked"], "default_config": {"confidence": 0.5}},
    {"code": "riding_helmet", "name": "Riding Helmet Recognition", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "sports_motorsports", "description": "Detect helmet usage on motorcycle/bicycle riders", "supported_events": ["no_riding_helmet"], "default_config": {"confidence": 0.5}},
    {"code": "construction_vehicle", "name": "Construction Vehicle Warning", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "construction", "description": "Detect construction vehicles in restricted zones", "supported_events": ["construction_vehicle_detected"], "default_config": {"confidence": 0.5}},
    {"code": "dump_truck", "name": "Dump Truck Recognition", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "local_shipping", "description": "Detect dump trucks and check cover plate status", "supported_events": ["dump_truck_detected"], "default_config": {"confidence": 0.5}},
    {"code": "dump_truck_soiling", "name": "Dump Truck Rear Soiling", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "local_shipping", "description": "Detect soiling on dump truck rear", "supported_events": ["truck_soiling_detected"], "default_config": {"confidence": 0.5}},
    {"code": "charging_occupancy", "name": "Charging Station Vehicle Occupancy", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "ev_station", "description": "Detect non-charging vehicles occupying charging stations", "supported_events": ["charging_occupancy_violation"], "default_config": {"confidence": 0.5}},
    {"code": "parking_space", "name": "Parking Space Vehicle Detection", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "local_parking", "description": "Detect vehicle presence in parking spaces", "supported_events": ["parking_space_occupied"], "default_config": {"confidence": 0.5}},
    {"code": "electric_vehicle_indoor", "name": "Electric Vehicle Indoor Detection", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "electric_car", "description": "Detect electric vehicles in indoor areas", "supported_events": ["ev_indoor_detected"], "default_config": {"confidence": 0.5}},
    {"code": "tricycle_passenger", "name": "Tricycle Passenger Recognition", "category": "vehicle_traffic", "model_type": "yolov8", "icon": "pedal_bike", "description": "Detect passengers on tricycles", "supported_events": ["tricycle_passenger_detected"], "default_config": {"confidence": 0.5}},

    # ── Environmental ──
    {"code": "water_level_warning", "name": "Water Level Warning", "category": "environmental", "model_type": "custom_logic", "icon": "water", "description": "Monitor water level changes for flood warning", "supported_events": ["water_level_alert"], "default_config": {"threshold_pixels": 100}},
    {"code": "trash_overflow", "name": "Trash Bin Overflow", "category": "environmental", "model_type": "yolov8", "icon": "delete", "description": "Detect overflowing trash bins", "supported_events": ["trash_overflow_detected"], "default_config": {"confidence": 0.5}},
    {"code": "garbage_exposure", "name": "Garbage Exposure Detection", "category": "environmental", "model_type": "yolov8", "icon": "delete_sweep", "description": "Detect exposed garbage on streets", "supported_events": ["garbage_exposed"], "default_config": {"confidence": 0.5}},
    {"code": "accumulated_debris", "name": "Accumulated Garbage and Debris", "category": "environmental", "model_type": "yolov8", "icon": "recycling", "description": "Detect accumulated garbage and debris", "supported_events": ["debris_detected"], "default_config": {"confidence": 0.5}},
    {"code": "road_damage", "name": "Road Damage Detection", "category": "environmental", "model_type": "yolov8", "icon": "warning", "description": "Detect potholes and road surface damage", "supported_events": ["road_damage_detected"], "default_config": {"confidence": 0.5}},
    {"code": "road_water", "name": "Road Water Accumulation", "category": "environmental", "model_type": "yolov8", "icon": "water", "description": "Detect water accumulation on roads", "supported_events": ["road_water_detected"], "default_config": {"confidence": 0.5}},
    {"code": "liquid_accumulation", "name": "Liquid Accumulation Recognition", "category": "environmental", "model_type": "yolov8", "icon": "water_drop", "description": "Detect liquid accumulation in indoor areas", "supported_events": ["liquid_detected"], "default_config": {"confidence": 0.5}},
    {"code": "manhole_cover", "name": "Manhole Cover Anomaly", "category": "environmental", "model_type": "yolov8", "icon": "circle", "description": "Detect displaced or missing manhole covers", "supported_events": ["manhole_anomaly_detected"], "default_config": {"confidence": 0.5}},
    {"code": "exposed_loess", "name": "Exposed Loess Detection", "category": "environmental", "model_type": "yolov8", "icon": "landscape", "description": "Detect exposed loess/soil at construction sites", "supported_events": ["exposed_loess_detected"], "default_config": {"confidence": 0.5}},
    {"code": "grain_surface_anomaly", "name": "Grain Surface Anomaly Monitoring", "category": "environmental", "model_type": "yolov8", "icon": "grass", "description": "Monitor grain surface for anomalies in silos", "supported_events": ["grain_anomaly_detected"], "default_config": {"confidence": 0.5}},

    # ── Industrial Equipment ──
    {"code": "conveyor_start_stop", "name": "Conveyor Belt Start/Stop", "category": "industrial_equipment", "model_type": "custom_logic", "icon": "conveyor_belt", "description": "Detect conveyor belt operational status", "supported_events": ["conveyor_status_changed"], "default_config": {"confidence": 0.5}},
    {"code": "conveyor_foreign_object", "name": "Conveyor Belt Foreign Object", "category": "industrial_equipment", "model_type": "yolov8", "icon": "warning", "description": "Detect foreign objects on conveyor belts", "supported_events": ["foreign_object_detected"], "default_config": {"confidence": 0.5}},
    {"code": "conveyor_deviation", "name": "Conveyor Belt Deviation", "category": "industrial_equipment", "model_type": "custom_logic", "icon": "swap_horiz", "description": "Detect conveyor belt misalignment", "supported_events": ["belt_deviation_detected"], "default_config": {"threshold_pixels": 50}},
    {"code": "conveyor_coal_volume", "name": "Conveyor Belt Coal Volume", "category": "industrial_equipment", "model_type": "yolov8", "icon": "assessment", "description": "Estimate coal volume on conveyor belt", "supported_events": ["volume_measured"], "default_config": {"confidence": 0.5}},
    {"code": "conveyor_large_coal", "name": "Conveyor Belt Large Coal Block", "category": "industrial_equipment", "model_type": "yolov8", "icon": "crop_square", "description": "Detect oversized coal blocks on conveyor", "supported_events": ["large_coal_detected"], "default_config": {"confidence": 0.5}},
    {"code": "conveyor_chute_blockage", "name": "Conveyor Belt Chute Blockage", "category": "industrial_equipment", "model_type": "yolov8", "icon": "block", "description": "Detect discharge chute blockage", "supported_events": ["chute_blocked"], "default_config": {"confidence": 0.5}},
    {"code": "mining_equipment_status", "name": "Mining Equipment Operation Status", "category": "industrial_equipment", "model_type": "custom_logic", "icon": "precision_manufacturing", "description": "Monitor mining equipment operational status", "supported_events": ["equipment_status_changed"], "default_config": {}},
    {"code": "knife_switch_status", "name": "Knife Switch Open/Close Judgment", "category": "industrial_equipment", "model_type": "yolov8", "icon": "toggle_on", "description": "Detect switch/switchgear open or closed status", "supported_events": ["switch_status_changed"], "default_config": {"confidence": 0.5}},
    {"code": "warehouse_door", "name": "Warehouse Door Open/Close Detection", "category": "industrial_equipment", "model_type": "yolov8", "icon": "door_front", "description": "Detect warehouse double door open/close status", "supported_events": ["door_status_changed"], "default_config": {"confidence": 0.5}},
    {"code": "guardrail_opening", "name": "Opening Guardrail Recognition", "category": "industrial_equipment", "model_type": "yolov8", "icon": "fence", "description": "Detect opened guardrails in hazardous areas", "supported_events": ["guardrail_opened"], "default_config": {"confidence": 0.5}},

    # ── Face Recognition ──
    {"code": "face_capture", "name": "Face Capture and Recognition", "category": "face_recognition", "model_type": "insightface", "icon": "face", "description": "Capture and recognize faces from video stream", "supported_events": ["face_recognized", "unknown_face_detected"], "default_config": {"confidence": 0.6}},
    {"code": "pedestrian_attribute", "name": "Pedestrian Attribute Recognition", "category": "face_recognition", "model_type": "yolov8", "icon": "person_search", "description": "Recognize pedestrian attributes (age, gender, clothing)", "supported_events": ["attributes_recognized"], "default_config": {"confidence": 0.5}},
    {"code": "personnel_retrieval", "name": "Personnel Retrieval", "category": "face_recognition", "model_type": "insightface", "icon": "person_pin", "description": "Search and match personnel by face across cameras", "supported_events": ["person_matched"], "default_config": {"confidence": 0.6}},

    # ── Object Detection ──
    {"code": "left_object", "name": "Object Left Behind Detection", "category": "object_detection", "model_type": "custom_logic", "icon": "inventory_2", "description": "Detect objects left unattended for extended time", "supported_events": ["object_left_detected"], "default_config": {"confidence": 0.5, "duration_seconds": 120}},
    {"code": "weapon_detection", "name": "Weapon Detection", "category": "object_detection", "model_type": "yolov8", "icon": "gpp_bad", "description": "Detect weapons and dangerous objects", "supported_events": ["weapon_detected"], "default_config": {"confidence": 0.5}},
    {"code": "luggage_detection", "name": "Luggage Detection", "category": "object_detection", "model_type": "yolov8", "icon": "luggage", "description": "Detect luggage and bags in monitored areas", "supported_events": ["luggage_detected"], "default_config": {"confidence": 0.5}},
    {"code": "stroller_detection", "name": "Stroller Detection", "category": "object_detection", "model_type": "yolov8", "icon": "child_friendly", "description": "Detect baby strollers in public areas", "supported_events": ["stroller_detected"], "default_config": {"confidence": 0.5}},
    {"code": "passage_blockage", "name": "Passage Blockage Detection", "category": "object_detection", "model_type": "yolov8", "icon": "block", "description": "Detect material disorder blocking passages", "supported_events": ["passage_blocked"], "default_config": {"confidence": 0.5}},
    {"code": "road_objects", "name": "Road Object Recognition", "category": "object_detection", "model_type": "yolov8", "icon": "warning", "description": "Recognize common road objects (4 types)", "supported_events": ["road_object_detected"], "default_config": {"confidence": 0.5}},
    {"code": "banner_detection", "name": "Banner Detection", "category": "object_detection", "model_type": "yolov8", "icon": "flag", "description": "Detect banners and signs in public areas", "supported_events": ["banner_detected"], "default_config": {"confidence": 0.5}},
    {"code": "traffic_barrier_anomaly", "name": "Traffic Barrier Anomaly", "category": "object_detection", "model_type": "yolov8", "icon": "do_not_disturb", "description": "Detect displaced or damaged traffic barriers", "supported_events": ["barrier_anomaly_detected"], "default_config": {"confidence": 0.5}},
    {"code": "oil_tanker", "name": "Oil Tanker Detection", "category": "object_detection", "model_type": "yolov8", "icon": "local_gas_station", "description": "Detect oil tanker vehicles at facilities", "supported_events": ["oil_tanker_detected"], "default_config": {"confidence": 0.5}},
    {"code": "wheel_chock", "name": "Wheel Chock Detection", "category": "object_detection", "model_type": "yolov8", "icon": "square", "description": "Detect presence of wheel chocks on parked vehicles", "supported_events": ["no_wheel_chock"], "default_config": {"confidence": 0.5}},
    {"code": "grounding_clamp", "name": "Static Grounding Clamp Detection", "category": "object_detection", "model_type": "yolov8", "icon": "electrical_services", "description": "Detect static grounding clamp connection", "supported_events": ["grounding_not_connected"], "default_config": {"confidence": 0.5}},
    {"code": "text_recognition", "name": "General Scene Text Recognition", "category": "object_detection", "model_type": "custom_logic", "icon": "text_fields", "description": "Recognize text in general scenes (OCR)", "supported_events": ["text_recognized"], "default_config": {"confidence": 0.5}},
    {"code": "pole_toppling", "name": "Pole Toppling Judgment", "category": "object_detection", "model_type": "yolov8", "icon": "signal_cellular_alt", "description": "Detect toppled poles or pillars", "supported_events": ["pole_toppled"], "default_config": {"confidence": 0.5}},
    {"code": "power_grid_nameplate", "name": "Power Grid Nameplate Recognition", "category": "object_detection", "model_type": "custom_logic", "icon": "qr_code", "description": "Recognize nameplates on power grid equipment", "supported_events": ["nameplate_recognized"], "default_config": {"confidence": 0.5}},

    # ── Maritime ──
    {"code": "ship_traffic", "name": "Ship Traffic Flow Detection", "category": "maritime", "model_type": "yolov8", "icon": "directions_boat", "description": "Monitor ship traffic flow in waterways", "supported_events": ["ship_traffic_updated"], "default_config": {"confidence": 0.5}},
    {"code": "ship_count", "name": "Ship Count Detection", "category": "maritime", "model_type": "yolov8", "icon": "directions_boat", "description": "Count ships in monitored waterway", "supported_events": ["ship_count_updated"], "default_config": {"confidence": 0.5}},
    {"code": "ship_deviation", "name": "Ship Deviation", "category": "maritime", "model_type": "custom_logic", "icon": "explore_off", "description": "Detect ships deviating from designated routes", "supported_events": ["ship_deviation_detected"], "default_config": {"confidence": 0.5}},
    {"code": "ship_crossing_line", "name": "Ship Crossing Line", "category": "maritime", "model_type": "custom_logic", "icon": "timeline", "description": "Detect ships crossing virtual boundary lines", "supported_events": ["ship_line_crossed"], "default_config": {"confidence": 0.5}},
    {"code": "ship_classification", "name": "Ship Classification", "category": "maritime", "model_type": "yolov8", "icon": "category", "description": "Classify ship types (cargo, fishing, etc.)", "supported_events": ["ship_classified"], "default_config": {"confidence": 0.5}},
    {"code": "ship_name", "name": "Ship Name Recognition", "category": "maritime", "model_type": "custom_logic", "icon": "label", "description": "Recognize ship names from video", "supported_events": ["ship_name_recognized"], "default_config": {"confidence": 0.5}},
    {"code": "cargo_load_type", "name": "Cargo Ship Load Type", "category": "maritime", "model_type": "yolov8", "icon": "inventory", "description": "Classify cargo load types on ships", "supported_events": ["cargo_type_identified"], "default_config": {"confidence": 0.5}},
    {"code": "no_life_jacket", "name": "Crew No Life Jacket", "category": "maritime", "model_type": "yolov8", "icon": "life_jacket", "description": "Detect crew members without life jackets", "supported_events": ["no_life_jacket_detected"], "default_config": {"confidence": 0.5}},
    {"code": "no_flag_hoisting", "name": "No Flag Hoisting Detection", "category": "maritime", "model_type": "yolov8", "icon": "flag", "description": "Detect vessels not hoisting required flags", "supported_events": ["no_flag_detected"], "default_config": {"confidence": 0.5}},
    {"code": "fishing_boat", "name": "Fishing Boat Detection", "category": "maritime", "model_type": "yolov8", "icon": "phishing", "description": "Detect fishing boats in restricted waters", "supported_events": ["fishing_boat_detected"], "default_config": {"confidence": 0.5}},
    {"code": "river_floating", "name": "River Floating Object", "category": "maritime", "model_type": "yolov8", "icon": "water", "description": "Detect floating objects and debris in rivers", "supported_events": ["floating_object_detected"], "default_config": {"confidence": 0.5}},

    # ── Miscellaneous ──
    {"code": "abnormal_video", "name": "Abnormal Video Feed Recognition", "category": "object_detection", "model_type": "custom_logic", "icon": "videocam_off", "description": "Detect camera tampering, obstruction, or signal loss", "supported_events": ["abnormal_feed_detected"], "default_config": {"check_interval_seconds": 10}},
    {"code": "camera_movement", "name": "Camera Movement Detection", "category": "object_detection", "model_type": "custom_logic", "icon": "screen_rotation", "description": "Detect unexpected camera movement or repositioning", "supported_events": ["camera_moved"], "default_config": {"threshold_pixels": 20}},
    {"code": "rat_infestation", "name": "Rat Infestation Recognition", "category": "environmental", "model_type": "yolov8", "icon": "pest_control", "description": "Detect rats in kitchen/restaurant environments", "supported_events": ["rat_detected"], "default_config": {"confidence": 0.5}},
    {"code": "delivery_personnel", "name": "Delivery Personnel Recognition", "category": "object_detection", "model_type": "yolov8", "icon": "delivery_dining", "description": "Recognize delivery personnel by uniform/vehicle", "supported_events": ["delivery_person_detected"], "default_config": {"confidence": 0.5}},
    {"code": "street_vendor", "name": "Unlicensed Street Vendor", "category": "environmental", "model_type": "yolov8", "icon": "store", "description": "Detect unlicensed street vendors", "supported_events": ["street_vendor_detected"], "default_config": {"confidence": 0.5}},
    {"code": "store_front_occupation", "name": "Store Front Road Occupation", "category": "environmental", "model_type": "yolov8", "icon": "storefront", "description": "Detect store front occupying road space", "supported_events": ["road_occupation_detected"], "default_config": {"confidence": 0.5}},
    {"code": "street_drying", "name": "Street Drying and Hanging", "category": "environmental", "model_type": "yolov8", "icon": "dry", "description": "Detect clothes drying in public spaces", "supported_events": ["street_drying_detected"], "default_config": {"confidence": 0.5}},
    {"code": "large_waste", "name": "Large Waste Detection", "category": "environmental", "model_type": "yolov8", "icon": "delete_forever", "description": "Detect large waste items in residential areas", "supported_events": ["large_waste_detected"], "default_config": {"confidence": 0.5}},
    {"code": "construction_road", "name": "Construction Road Occupation", "category": "environmental", "model_type": "yolov8", "icon": "engineering", "description": "Detect construction activities occupying roads", "supported_events": ["construction_road_detected"], "default_config": {"confidence": 0.5}},
    {"code": "warehouse_collision", "name": "Warehouse Human-Vehicle Collision Warning", "category": "intrusion_security", "model_type": "custom_logic", "icon": "warning", "description": "Warn when humans and vehicles are too close in warehouses", "supported_events": ["collision_warning"], "default_config": {"min_distance_pixels": 100}, "config_schema": {"type": "object", "title": "Warehouse collision", "properties": {"min_distance_pixels": {"type": "integer", "title": "Minimum safe distance (px)", "minimum": 10, "default": 100}}}},
    {"code": "human_vehicle_anticollision", "name": "Mining Human-Vehicle Anti-collision", "category": "intrusion_security", "model_type": "custom_logic", "icon": "warning", "description": "Anti-collision system for mining vehicles and personnel", "supported_events": ["mining_collision_warning"], "default_config": {"min_distance_pixels": 100}, "config_schema": {"type": "object", "title": "Mining anti-collision", "properties": {"min_distance_pixels": {"type": "integer", "title": "Minimum safe distance (px)", "minimum": 10, "default": 100}}}},
    {"code": "line_crossing", "name": "Line Crossing", "category": "behavior_analysis", "model_type": "custom_logic", "icon": "trending_up", "description": "Trigger when a tracked object crosses a polyline.", "supported_events": ["line_crossing_detected"], "default_config": {"line": []}, "config_schema": {"type": "object", "title": "Line crossing", "properties": {"line": {"type": "array", "title": "Polyline (>=2 vertices)", "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}, "minItems": 2}}, "required": ["line"]}},
    {"code": "dwell_time", "name": "Dwell Time Analytics", "category": "behavior_analysis", "model_type": "custom_logic", "icon": "schedule", "description": "Annotate detections with how long they have been visible.", "supported_events": ["dwell_time_recorded"], "default_config": {"min_seconds": 0}, "config_schema": {"type": "object", "title": "Dwell time", "properties": {"min_seconds": {"type": "number", "title": "Min visible seconds before reporting", "minimum": 0, "default": 0}}}},
    {"code": "crowd_count_zone", "name": "Crowd Count (Zone)", "category": "crowd_counting", "model_type": "custom_logic", "icon": "groups", "description": "Trigger when ≥ N tracked targets are inside a polygon zone.", "supported_events": ["crowd_count_exceeded"], "default_config": {"polygon": [], "min_count": 5, "labels": ["person"]}, "config_schema": {"type": "object", "title": "Crowd in zone", "properties": {"polygon": {"type": "array", "title": "Zone polygon", "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}, "minItems": 3}, "min_count": {"type": "integer", "title": "Threshold count", "minimum": 1, "default": 5}, "labels": {"type": "array", "title": "Labels to count", "items": {"type": "string"}, "default": ["person"]}}, "required": ["polygon", "min_count"]}},
]


async def seed_algorithms() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        existing = await db.execute(select(AlgorithmDefinition.code))
        existing_codes = {row[0] for row in existing.fetchall()}

        added = 0
        for algo in ALGORITHMS:
            if algo["code"] in existing_codes:
                continue

            definition = AlgorithmDefinition(
                code=algo["code"],
                name=algo["name"],
                category=algo["category"],
                description=algo.get("description", ""),
                model_type=algo["model_type"],
                default_weights=algo.get("default_weights"),
                default_config=algo.get("default_config"),
                config_schema=algo.get("config_schema"),
                supported_events=algo.get("supported_events"),
                icon=algo.get("icon"),
                is_builtin=True,
                is_active=True,
            )
            db.add(definition)
            added += 1

        await db.commit()

    await engine.dispose()

    print(f"Seeded {added} algorithms ({len(ALGORITHMS)} total defined, {len(existing_codes)} already existed)")


if __name__ == "__main__":
    asyncio.run(seed_algorithms())
