#!/usr/bin/env python3
"""
EXIF Extractor — extract metadata from images.
Supports: JPEG, PNG, TIFF, WebP, GIF, BMP, ICO, RAF, CR2, NEF, ORF, RW2.
Pure Python via exifread library. No system dependencies.
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

USER_AGENT = "osint-helper-exif/1.0"
TIMEOUT = 10

# ─── Tag categories ──────────────────────────────────────────────────────────────

GPS_TAGS = {
    "GPS GPSLatitude": "Latitude",
    "GPS GPSLatitudeRef": "Latitude Ref",
    "GPS GPSLongitude": "Longitude",
    "GPS GPSLongitudeRef": "Longitude Ref",
    "GPS GPSAltitude": "Altitude",
    "GPS GPSAltitudeRef": "Altitude Ref",
    "GPS GPSDateStamp": "GPS Date",
    "GPS GPSTimeStamp": "GPS Time",
}

DEVICE_TAGS = {
    "Image Model": "Camera Model",
    "Image Make": "Camera Make",
    "Image Software": "Software",
    "Image DateTime": "Date/Time Original",
    "Image DateTimeOriginal": "Date/Time Original",
    "Image DateTimeDigitized": "Date/Time Digitized",
    "EXIF LensModel": "Lens Model",
    "EXIF LensMake": "Lens Make",
    "EXIF BodySerialNumber": "Body Serial Number",
    "EXIF LensSerialNumber": "Lens Serial Number",
    "EXIF CameraOwnerName": "Owner Name",
    "EXIF UserComment": "User Comment",
    "GPS GPSProcessingMethod": "GPS Processing Method",
    "GPS GPSAreaInformation": "GPS Area Info",
}

BROAD_TAGS = {
    "Image ImageDescription": "Description",
    "Image Artist": "Artist",
    "Image Copyright": "Copyright",
    "Image Software": "Software",
    "Image Orientation": "Orientation",
    "EXIF ExifVersion": "EXIF Version",
    "EXIF Flash": "Flash",
    "EXIF ISOSpeedRatings": "ISO",
    "EXIF FNumber": "F-Number",
    "EXIF ExposureTime": "Exposure Time",
    "EXIF FocalLength": "Focal Length",
    "EXIF FocalLengthIn35mmFilm": "35mm Focal Length",
    "EXIF ShutterSpeedValue": "Shutter Speed",
    "EXIF ApertureValue": "Aperture",
    "EXIF BrightnessValue": "Brightness",
    "EXIF ExposureBiasValue": "Exposure Bias",
    "EXIF MeteringMode": "Metering Mode",
    "EXIF WhiteBalance": "White Balance",
    "EXIF ExposureProgram": "Exposure Program",
    "EXIF ExposureMode": "Exposure Mode",
    "EXIF Flash": "Flash",
    "EXIF ColorSpace": "Color Space",
    "EXIF SceneType": "Scene Type",
    "EXIF CustomRendered": "Custom Rendered",
    "EXIF DigitalZoomRatio": "Digital Zoom",
    "EXIF GainControl": "Gain Control",
    "EXIF Contrast": "Contrast",
    "EXIF Saturation": "Saturation",
    "EXIF Sharpness": "Sharpness",
    "Image XResolution": "X Resolution",
    "Image YResolution": "Y Resolution",
    "Image ResolutionUnit": "Resolution Unit",
    "Image BitsPerSample": "Bits/Sample",
    "Image SamplesPerPixel": "Samples/Pixel",
}


# ─── Fetch ────────────────────────────────────────────────────────────────────


def fetch_bytes(url: str, timeout: int = TIMEOUT) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:
        return None


# ─── Parse ──────────────────────────────────────────────────────────────────────


def parse_exif(data: bytes) -> dict[str, Any]:
    import exifread

    try:
        tags = exifread.process_file(
            BytesIO(data),
            details=False,
            strict=False,
            decode_metadata=True,
        )
    except Exception:
        return {}

    result: dict[str, Any] = {}
    for key, val in tags.items():
        result[key] = str(val)

    return result


def format_gps(lat: float, lon: float) -> str:
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=16/{lat}/{lon}"


def extract_coordinates(tags: dict[str, Any]) -> tuple[float | None, float | None]:
    try:
        lat_tag = tags.get("GPS GPSLatitude", "")
        lat_ref = tags.get("GPS GPSLatitudeRef", "N")
        lon_tag = tags.get("GPS GPSLongitude", "")
        lon_ref = tags.get("GPS GPSLongitudeRef", "E")

        if not lat_tag or not lon_tag:
            return None, None

        def dms_to_deg(dms_val: str) -> float:
            val_str = str(dms_val).replace("[", "").replace("]", "")
            parts = [p.strip() for p in val_str.split(",")]
            deg = float(parts[0])
            mn = float(parts[1])
            sec = float(parts[2])
            return deg + mn / 60 + sec / 3600

        lat = dms_to_deg(lat_tag)
        lon = dms_to_deg(lon_tag)
        if lat_ref.upper() == "S":
            lat = -lat
        if lon_ref.upper() == "W":
            lon = -lon
        return lat, lon
    except Exception:
        return None, None


# ─── Formatters ────────────────────────────────────────────────────────────────


def format_discord(tags: dict[str, Any], source_url: str | None = None) -> str:
    lines: list[str] = ["**📸 EXIF Metadata**"]
    if source_url:
        lines.append(f"Source: {source_url}")

    # GPS
    lat, lon = extract_coordinates(tags)
    if lat is not None and lon is not None:
        lines.append(f"\n🌍 **Location Found!**")
        lines.append(f"  Lat: `{lat:.6f}` | Lon: `{lon:.6f}`")
        lines.append(f"  Map: {format_gps(lat, lon)}")
        gps_data = []
        for tag, label in GPS_TAGS.items():
            if tag in tags and tags[tag]:
                gps_data.append(f"{label}: `{tags[tag]}`")
        if gps_data:
            lines.append("  Raw GPS: " + " | ".join(gps_data))
    else:
        lines.append(f"\n🌍 No GPS data found")

    # Device
    device_lines = [f"{label}: `{tags[tag]}`" for tag, label in DEVICE_TAGS.items() if tag in tags]
    if device_lines:
        lines.append(f"\n📱 **Device / Timestamps**")
        for line in device_lines:
            lines.append(f"  {line}")

    # Broad info
    broad_lines = [f"{label}: `{tags[tag]}`" for tag, label in BROAD_TAGS.items() if tag in tags]
    if broad_lines:
        lines.append(f"\n📋 **Image Info**")
        for line in broad_lines:
            lines.append(f"  {line}")

    if not lines:
        lines.append("\n⚠️ No EXIF data found — image may be stripped")

    lines.append(f"\n_Extracted via EdgeIQ OSINT toolkit_")
    return "\n".join(lines)


def format_json(tags: dict[str, Any], source_url: str | None = None) -> str:
    import json

    lat, lon = extract_coordinates(tags)
    out: dict[str, Any] = {
        "gps": {"latitude": lat, "longitude": lon, "map_url": format_gps(lat, lon) if lat else None} if lat else None,
        "device": {},
        "image_info": {},
        "raw": tags,
    }
    for tag, label in DEVICE_TAGS.items():
        if tag in tags:
            out["device"][label.lower()] = str(tags[tag])
    for tag, label in BROAD_TAGS.items():
        if tag in tags:
            out["image_info"][label.lower()] = str(tags[tag])
    return json.dumps(out, indent=2)


# ─── CLI ──────────────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(description="EXIF Metadata Extractor")
    parser.add_argument("source", help="Image URL or local file path")
    parser.add_argument("--format", choices=["discord", "json", "simple"], default="discord")
    args = parser.parse_args()

    # Load data
    if args.source.startswith(("http://", "https://")):
        data = fetch_bytes(args.source)
    else:
        path = Path(args.source)
        if path.is_file():
            data = path.read_bytes()
        else:
            print(f"Error: file not found: {args.source}")
            return 1

    if not data:
        print("Error: could not read image data")
        return 1

    tags = parse_exif(data)
    if args.format == "discord":
        print(format_discord(tags, args.source if args.source.startswith(("http://", "https://")) else None))
    elif args.format == "json":
        print(format_json(tags, args.source))
    else:
        for key, val in tags.items():
            print(f"{key}: {val}")

    return 0


# Import BytesIO for the parse function
from io import BytesIO

if __name__ == "__main__":
    raise SystemExit(main())
