"""Representative Cat DG rating ladder, IS 7098 XLPE cable tables, MCCB/ACB frames, and Indian site presets."""

from __future__ import annotations

from typing import Any

# Representative 50 Hz / 415 V Cat® diesel generator catalog data for engineering sizing studies.
# Typical values based on Cat C-Series / 3500-Series 1500 RPM brushless PMG/AREP gensets.
CAT_GENSET_CATALOG: list[dict[str, Any]] = [
    {"model": "DE33E0", "series": "C3.3", "iso_prime_kva": 30, "iso_standby_kva": 33, "xd_pp": 0.16, "xd_p": 0.25, "H": 0.65, "fuel_75": 6.1, "fuel_100": 8.0},
    {"model": "DE65E0", "series": "C4.4", "iso_prime_kva": 60, "iso_standby_kva": 65, "xd_pp": 0.16, "xd_p": 0.26, "H": 0.72, "fuel_75": 11.4, "fuel_100": 15.0},
    {"model": "DE110E2", "series": "C4.4", "iso_prime_kva": 100, "iso_standby_kva": 110, "xd_pp": 0.15, "xd_p": 0.24, "H": 0.78, "fuel_75": 17.8, "fuel_100": 23.4},
    {"model": "DE165E0", "series": "C7.1", "iso_prime_kva": 150, "iso_standby_kva": 165, "xd_pp": 0.15, "xd_p": 0.24, "H": 0.85, "fuel_75": 26.2, "fuel_100": 34.5},
    {"model": "DE220E0", "series": "C7.1", "iso_prime_kva": 200, "iso_standby_kva": 220, "xd_pp": 0.145, "xd_p": 0.23, "H": 0.90, "fuel_75": 33.8, "fuel_100": 44.6},
    {"model": "DE275E0", "series": "C9", "iso_prime_kva": 250, "iso_standby_kva": 275, "xd_pp": 0.145, "xd_p": 0.23, "H": 0.95, "fuel_75": 42.1, "fuel_100": 55.4},
    {"model": "DE350E0", "series": "C13", "iso_prime_kva": 320, "iso_standby_kva": 350, "xd_pp": 0.14, "xd_p": 0.22, "H": 1.00, "fuel_75": 52.8, "fuel_100": 69.5},
    {"model": "DE450E0", "series": "C15", "iso_prime_kva": 400, "iso_standby_kva": 450, "xd_pp": 0.14, "xd_p": 0.22, "H": 1.05, "fuel_75": 65.0, "fuel_100": 85.2},
    {"model": "DE550E0", "series": "C15", "iso_prime_kva": 500, "iso_standby_kva": 550, "xd_pp": 0.135, "xd_p": 0.21, "H": 1.12, "fuel_75": 79.4, "fuel_100": 104.5},
    {"model": "DE680E0", "series": "C18", "iso_prime_kva": 625, "iso_standby_kva": 680, "xd_pp": 0.135, "xd_p": 0.21, "H": 1.18, "fuel_75": 98.2, "fuel_100": 129.0},
    {"model": "C27 DITA", "series": "C27", "iso_prime_kva": 750, "iso_standby_kva": 825, "xd_pp": 0.13, "xd_p": 0.20, "H": 1.28, "fuel_75": 116.5, "fuel_100": 153.5},
    {"model": "C32 DITA", "series": "C32", "iso_prime_kva": 1010, "iso_standby_kva": 1100, "xd_pp": 0.13, "xd_p": 0.20, "H": 1.38, "fuel_75": 152.0, "fuel_100": 201.0},
    {"model": "3512B HD", "series": "3500", "iso_prime_kva": 1250, "iso_standby_kva": 1400, "xd_pp": 0.125, "xd_p": 0.195, "H": 1.55, "fuel_75": 188.0, "fuel_100": 248.0},
    {"model": "3512C", "series": "3500", "iso_prime_kva": 1500, "iso_standby_kva": 1650, "xd_pp": 0.125, "xd_p": 0.195, "H": 1.65, "fuel_75": 225.0, "fuel_100": 296.0},
    {"model": "3516B HD", "series": "3500", "iso_prime_kva": 2000, "iso_standby_kva": 2250, "xd_pp": 0.12, "xd_p": 0.19, "H": 1.82, "fuel_75": 295.0, "fuel_100": 389.0},
    {"model": "3516C", "series": "3500", "iso_prime_kva": 2250, "iso_standby_kva": 2500, "xd_pp": 0.12, "xd_p": 0.19, "H": 1.95, "fuel_75": 334.0, "fuel_100": 441.0},
]

# IS 7098 (Part 1) XLPE 90°C insulated armoured 3.5C (for >=25 sq.mm) / 4C (<=16 sq.mm) cable data
# ampacity_air_a at 40°C ambient reference; R (AC at 90°C, ohm/km); X (50 Hz, ohm/km)
XLPE_CABLES_AL: list[dict[str, Any]] = [
    {"size": 10, "cores": "4C", "amp_air": 52, "r": 3.95, "x": 0.095},
    {"size": 16, "cores": "4C", "amp_air": 70, "r": 2.46, "x": 0.090},
    {"size": 25, "cores": "3.5C", "amp_air": 95, "r": 1.54, "x": 0.086},
    {"size": 35, "cores": "3.5C", "amp_air": 115, "r": 1.11, "x": 0.084},
    {"size": 50, "cores": "3.5C", "amp_air": 140, "r": 0.822, "x": 0.082},
    {"size": 70, "cores": "3.5C", "amp_air": 175, "r": 0.568, "x": 0.080},
    {"size": 95, "cores": "3.5C", "amp_air": 215, "r": 0.411, "x": 0.079},
    {"size": 120, "cores": "3.5C", "amp_air": 248, "r": 0.325, "x": 0.078},
    {"size": 150, "cores": "3.5C", "amp_air": 285, "r": 0.265, "x": 0.077},
    {"size": 185, "cores": "3.5C", "amp_air": 328, "r": 0.211, "x": 0.076},
    {"size": 240, "cores": "3.5C", "amp_air": 388, "r": 0.161, "x": 0.075},
    {"size": 300, "cores": "3.5C", "amp_air": 442, "r": 0.130, "x": 0.074},
    {"size": 400, "cores": "3.5C", "amp_air": 510, "r": 0.102, "x": 0.073},
]

XLPE_CABLES_CU: list[dict[str, Any]] = [
    {"size": 6, "cores": "4C", "amp_air": 50, "r": 3.93, "x": 0.098},
    {"size": 10, "cores": "4C", "amp_air": 68, "r": 2.33, "x": 0.093},
    {"size": 16, "cores": "4C", "amp_air": 91, "r": 1.47, "x": 0.089},
    {"size": 25, "cores": "3.5C", "amp_air": 121, "r": 0.927, "x": 0.085},
    {"size": 35, "cores": "3.5C", "amp_air": 148, "r": 0.668, "x": 0.083},
    {"size": 50, "cores": "3.5C", "amp_air": 179, "r": 0.494, "x": 0.081},
    {"size": 70, "cores": "3.5C", "amp_air": 225, "r": 0.342, "x": 0.079},
    {"size": 95, "cores": "3.5C", "amp_air": 274, "r": 0.247, "x": 0.078},
    {"size": 120, "cores": "3.5C", "amp_air": 318, "r": 0.196, "x": 0.077},
    {"size": 150, "cores": "3.5C", "amp_air": 364, "r": 0.159, "x": 0.076},
    {"size": 185, "cores": "3.5C", "amp_air": 418, "r": 0.128, "x": 0.075},
    {"size": 240, "cores": "3.5C", "amp_air": 495, "r": 0.098, "x": 0.074},
    {"size": 300, "cores": "3.5C", "amp_air": 565, "r": 0.080, "x": 0.073},
    {"size": 400, "cores": "3.5C", "amp_air": 655, "r": 0.064, "x": 0.072},
]

# Laying method & grouping derating factors (typical industrial cable tray / duct / trench)
LAYING_DERATING: dict[str, float] = {
    "air": 1.00,
    "tray": 0.85,
    "duct": 0.72,
    "buried": 0.80,
}

# IS/IEC 60947-2 standard frame ratings (Amperes)
BREAKER_FRAMES_A: list[int] = [
    63, 100, 125, 160, 200, 250, 320, 400, 630, 800, 1000, 1250, 1600, 2000, 2500, 3200, 4000, 5000
]

ICU_RATINGS_KA: list[int] = [25, 36, 50, 65, 85, 100]

# Realistic Indian Industrial Site Presets (nod to Gainwell North & East India Cat® footprint)
SITE_PRESETS: list[dict[str, Any]] = [
    {
        "id": "noida_auto",
        "label": "Noida Auto-Parts Plant (220 m, 42 °C)",
        "site": {
            "site_name": "Noida Precision Auto-Parts Plant",
            "voltage_v": 415,
            "frequency_hz": 50,
            "altitude_m": 220,
            "ambient_temp_c": 42,
            "turbocharged": True,
            "tropical_base_40c": False,
            "duty_type": "PRP",
            "headroom_pct": 20,
            "max_voltage_dip_pct": 15,
            "cable_material": "aluminium",
            "laying_method": "tray",
            "cable_length_m": 45,
            "max_cable_vdrop_pct": 3.0,
            "target_apfc_pf": 0.95,
        },
        "loads": [
            {"id": "m1", "name": "Screw Air Compressor", "category": "motor", "rated_kw": 75, "quantity": 1, "efficiency": 0.93, "power_factor": 0.85, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 1.0, "is_essential": True},
            {"id": "m2", "name": "Hydraulic Press Motor", "category": "motor", "rated_kw": 55, "quantity": 1, "efficiency": 0.92, "power_factor": 0.83, "starter_type": "dol", "dol_multiplier": 6.0, "diversity": 0.85, "is_essential": True},
            {"id": "m3", "name": "CNC Machining Line", "category": "motor", "rated_kw": 22, "quantity": 4, "efficiency": 0.91, "power_factor": 0.84, "starter_type": "vfd", "dol_multiplier": 6.0, "diversity": 0.8, "is_essential": True},
            {"id": "h1", "name": "Process Chiller & AHU", "category": "hvac", "rated_kw": 90, "quantity": 1, "efficiency": 0.94, "power_factor": 0.86, "starter_type": "soft_starter", "dol_multiplier": 5.5, "diversity": 0.9, "is_essential": True},
            {"id": "l1", "name": "High-Bay LED & Office", "category": "lighting", "rated_kw": 28, "quantity": 1, "efficiency": 1.0, "power_factor": 0.95, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.9, "is_essential": True},
            {"id": "u1", "name": "PLC / SCADA / Server UPS", "category": "ups", "rated_kw": 18, "quantity": 1, "efficiency": 0.95, "power_factor": 0.96, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 1.0, "is_essential": True},
        ],
    },
    {
        "id": "leh_high_alt",
        "label": "Leh High-Altitude Hub (3,500 m, 22 °C)",
        "site": {
            "site_name": "Leh High-Altitude Telecom & Cold Storage",
            "voltage_v": 415,
            "frequency_hz": 50,
            "altitude_m": 3500,
            "ambient_temp_c": 22,
            "turbocharged": True,
            "tropical_base_40c": False,
            "duty_type": "PRP",
            "headroom_pct": 20,
            "max_voltage_dip_pct": 15,
            "cable_material": "copper",
            "laying_method": "duct",
            "cable_length_m": 55,
            "max_cable_vdrop_pct": 3.0,
            "target_apfc_pf": 0.95,
        },
        "loads": [
            {"id": "m1", "name": "Ammonia Cold-Room Compressor", "category": "motor", "rated_kw": 45, "quantity": 2, "efficiency": 0.92, "power_factor": 0.84, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 0.9, "is_essential": True},
            {"id": "m2", "name": "Blower / Condenser Fan", "category": "motor", "rated_kw": 15, "quantity": 3, "efficiency": 0.90, "power_factor": 0.82, "starter_type": "dol", "dol_multiplier": 6.0, "diversity": 0.85, "is_essential": True},
            {"id": "r1", "name": "Space & Trace Heating", "category": "resistive", "rated_kw": 40, "quantity": 1, "efficiency": 1.0, "power_factor": 1.0, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.8, "is_essential": True},
            {"id": "u1", "name": "Telecom Rectifier / UPS", "category": "ups", "rated_kw": 50, "quantity": 1, "efficiency": 0.94, "power_factor": 0.96, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 1.0, "is_essential": True},
            {"id": "l1", "name": "Site Perimeter LED Lighting", "category": "lighting", "rated_kw": 12, "quantity": 1, "efficiency": 1.0, "power_factor": 0.95, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.9, "is_essential": True},
        ],
    },
    {
        "id": "shimla_hospital",
        "label": "Shimla Hospital (2,200 m, 28 °C)",
        "site": {
            "site_name": "Shimla Multi-Specialty Hospital",
            "voltage_v": 415,
            "frequency_hz": 50,
            "altitude_m": 2200,
            "ambient_temp_c": 28,
            "turbocharged": True,
            "tropical_base_40c": False,
            "duty_type": "ESP",
            "headroom_pct": 20,
            "max_voltage_dip_pct": 12,
            "cable_material": "copper",
            "laying_method": "tray",
            "cable_length_m": 40,
            "max_cable_vdrop_pct": 2.5,
            "target_apfc_pf": 0.96,
        },
        "loads": [
            {"id": "h1", "name": "OT Laminar HVAC & Chiller", "category": "hvac", "rated_kw": 110, "quantity": 1, "efficiency": 0.94, "power_factor": 0.86, "starter_type": "vfd", "dol_multiplier": 5.5, "diversity": 0.9, "is_essential": True},
            {"id": "m1", "name": "Hospital Fire & Jockey Pump", "category": "motor", "rated_kw": 37, "quantity": 1, "efficiency": 0.92, "power_factor": 0.84, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 1.0, "is_essential": True},
            {"id": "m2", "name": "Medical Vacuum / O2 Plant", "category": "motor", "rated_kw": 22, "quantity": 2, "efficiency": 0.91, "power_factor": 0.83, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 0.9, "is_essential": True},
            {"id": "u1", "name": "ICU / MRI / Imaging UPS", "category": "ups", "rated_kw": 85, "quantity": 1, "efficiency": 0.95, "power_factor": 0.97, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.95, "is_essential": True},
            {"id": "l1", "name": "Emergency Ward Lighting", "category": "lighting", "rated_kw": 35, "quantity": 1, "efficiency": 1.0, "power_factor": 0.95, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.95, "is_essential": True},
        ],
    },
    {
        "id": "baddi_pharma",
        "label": "Baddi Pharma Unit (430 m, 40 °C)",
        "site": {
            "site_name": "Baddi Cleanroom Pharma Facility",
            "voltage_v": 415,
            "frequency_hz": 50,
            "altitude_m": 430,
            "ambient_temp_c": 40,
            "turbocharged": True,
            "tropical_base_40c": True,
            "duty_type": "PRP",
            "headroom_pct": 25,
            "max_voltage_dip_pct": 15,
            "cable_material": "aluminium",
            "laying_method": "tray",
            "cable_length_m": 60,
            "max_cable_vdrop_pct": 3.0,
            "target_apfc_pf": 0.95,
        },
        "loads": [
            {"id": "m1", "name": "Cleanroom AHU Blower Bank", "category": "motor", "rated_kw": 30, "quantity": 4, "efficiency": 0.93, "power_factor": 0.85, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 0.95, "is_essential": True},
            {"id": "h1", "name": "Centrifugal Brine Chiller", "category": "hvac", "rated_kw": 160, "quantity": 1, "efficiency": 0.94, "power_factor": 0.87, "starter_type": "soft_starter", "dol_multiplier": 6.0, "diversity": 0.9, "is_essential": True},
            {"id": "m2", "name": "Fluid Bed Dryer Motor", "category": "motor", "rated_kw": 55, "quantity": 2, "efficiency": 0.92, "power_factor": 0.84, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 0.8, "is_essential": True},
            {"id": "r1", "name": "Autoclave & Steam Heater", "category": "resistive", "rated_kw": 75, "quantity": 1, "efficiency": 1.0, "power_factor": 1.0, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.75, "is_essential": True},
            {"id": "u1", "name": "BMS / QA Lab UPS", "category": "ups", "rated_kw": 25, "quantity": 1, "efficiency": 0.94, "power_factor": 0.96, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 1.0, "is_essential": True},
            {"id": "l1", "name": "Cleanroom LED Panels", "category": "lighting", "rated_kw": 22, "quantity": 1, "efficiency": 1.0, "power_factor": 0.95, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 1.0, "is_essential": True},
        ],
    },
    {
        "id": "guwahati_mill",
        "label": "Guwahati Rice Mill (55 m, 36 °C)",
        "site": {
            "site_name": "Guwahati Agro & Rice Mill",
            "voltage_v": 415,
            "frequency_hz": 50,
            "altitude_m": 55,
            "ambient_temp_c": 36,
            "turbocharged": True,
            "tropical_base_40c": False,
            "duty_type": "PRP",
            "headroom_pct": 15,
            "max_voltage_dip_pct": 18,
            "cable_material": "aluminium",
            "laying_method": "buried",
            "cable_length_m": 50,
            "max_cable_vdrop_pct": 3.0,
            "target_apfc_pf": 0.95,
        },
        "loads": [
            {"id": "m1", "name": "Hullers & Polisher Motors", "category": "motor", "rated_kw": 37, "quantity": 3, "efficiency": 0.90, "power_factor": 0.80, "starter_type": "dol", "dol_multiplier": 6.5, "diversity": 0.85, "is_essential": True},
            {"id": "m2", "name": "Bucket Elevator & Conveyor", "category": "motor", "rated_kw": 11, "quantity": 5, "efficiency": 0.89, "power_factor": 0.78, "starter_type": "dol", "dol_multiplier": 6.0, "diversity": 0.9, "is_essential": True},
            {"id": "m3", "name": "Color Sorter Air Compressor", "category": "motor", "rated_kw": 30, "quantity": 1, "efficiency": 0.92, "power_factor": 0.84, "starter_type": "star_delta", "dol_multiplier": 6.0, "diversity": 1.0, "is_essential": True},
            {"id": "l1", "name": "Mill Shed Lighting", "category": "lighting", "rated_kw": 14, "quantity": 1, "efficiency": 1.0, "power_factor": 0.90, "starter_type": "none", "dol_multiplier": 1.0, "diversity": 0.9, "is_essential": True},
        ],
    },
]
