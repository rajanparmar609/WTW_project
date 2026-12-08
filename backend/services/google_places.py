"""Google Places API service (New Places API)."""

import asyncio
import json
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import httpx
from backend.config import settings

logger = logging.getLogger(__name__)


@dataclass
class PlaceResult:
    """Normalized place result."""
    place_id: str
    name: str
    formatted_address: str
    location: Dict[str, float]  # lat, lng
    rating: Optional[float] = None
    user_ratings_total: Optional[int] = None
    types: List[str] = None
    business_status: Optional[str] = None
    price_level: Optional[int] = None
    website: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    opening_hours: Optional[Dict] = None
    photos: List[Dict] = None
    raw_data: Dict = None


class GooglePlacesService:
    """Service for interacting with Google Places API (New)."""

    BASE_URL = "https://places.googleapis.com/v1"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.GOOGLE_PLACES_API_KEY or settings.GOOGLE_MAPS_API_KEY
        self.client: Optional[httpx.AsyncClient] = None

        if not self.api_key:
            logger.warning("Google Places API key not configured")

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self.client is None or self.client.is_closed:
            self.client = httpx.AsyncClient(
                timeout=httpx.Timeout(settings.REQUEST_TIMEOUT),
                limits=httpx.Limits(max_connections=settings.DEFAULT_MAX_CONCURRENT_REQUESTS),
            )
        return self.client

    async def close(self):
        """Close HTTP client."""
        if self.client and not self.client.is_closed:
            await self.client.aclose()

    def _get_headers(self, field_mask: str) -> Dict[str, str]:
        """Get request headers with field mask."""
        return {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": field_mask,
        }

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        params: Optional[Dict] = None,
        field_mask: str = "*",
    ) -> Dict[str, Any]:
        """Make HTTP request to Places API."""
        client = await self._get_client()
        headers = self._get_headers(field_mask)
        url = f"{self.BASE_URL}{endpoint}"

        try:
            response = await client.request(
                method=method,
                url=url,
                json=data,
                params=params,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Places API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Places API request failed: {e}")
            raise

    async def text_search(
        self,
        query: str,
        location_bias: Optional[Dict] = None,
        location_restriction: Optional[Dict] = None,
        max_results: int = 20,
        language_code: str = "en",
        region_code: str = "IN",
    ) -> List[PlaceResult]:
        """
        Perform text search for places.

        Args:
            query: Search query (e.g., "restaurants in Ahmedabad")
            location_bias: Bias results to a location (lat, lng, radius)
            location_restriction: Restrict results to a location
            max_results: Maximum results to return (max 20 per page)
            language_code: Language code for results
            region_code: Region code for biasing

        Returns:
            List of PlaceResult objects
        """
        if not self.api_key:
            logger.info("No Google Places API key configured; using free OpenStreetMap search")
            return await self._osm_text_search(query=query, max_results=max_results)

        field_mask = (
            "places.id,places.displayName,places.formattedAddress,places.location,"
            "places.rating,places.userRatingCount,places.types,places.businessStatus,"
            "places.priceLevel,places.websiteUri,places.nationalPhoneNumber,"
            "places.regularOpeningHours,places.photos"
        )

        data = {
            "textQuery": query,
            "maxResultCount": min(max_results, 20),
            "languageCode": language_code,
            "regionCode": region_code,
        }

        if location_bias:
            data["locationBias"] = location_bias
        if location_restriction:
            data["locationRestriction"] = location_restriction

        response = await self._make_request("POST", "/places:searchText", data=data, field_mask=field_mask)

        places = response.get("places", [])
        return [self._parse_place(place) for place in places]

    async def _geocode_location(self, client: httpx.AsyncClient, location_str: str, headers: Dict[str, str]):
        """Geocode a city/area name using Photon, Nominatim, or built-in fallback."""
        known_cities = {
            "ahmedabad": ("23.0225", "72.5714"),
            "surat": ("21.1702", "72.8311"),
            "mumbai": ("19.0760", "72.8777"),
            "delhi": ("28.6139", "77.2090"),
            "new delhi": ("28.6139", "77.2090"),
            "bangalore": ("12.9716", "77.5946"),
            "bengaluru": ("12.9716", "77.5946"),
            "pune": ("18.5204", "73.8567"),
            "vadodara": ("22.3072", "73.1812"),
            "rajkot": ("22.3039", "70.8022"),
            "hyderabad": ("17.3850", "78.4867"),
            "chennai": ("13.0827", "80.2707"),
            "kolkata": ("22.5726", "88.3639"),
            "jaipur": ("26.9124", "75.7873"),
        }

        # 0. Try Geoapify Geocoding API if configured (fast & cloud-friendly)
        geo_key = settings.GEOAPIFY_API_KEY
        if geo_key:
            try:
                g_resp = await client.get(
                    "https://api.geoapify.com/v1/geocode/search",
                    params={"text": location_str, "limit": 1, "apiKey": geo_key},
                    timeout=10.0,
                )
                if g_resp.is_success:
                    feats = g_resp.json().get("features") or []
                    if feats:
                        coords = feats[0].get("geometry", {}).get("coordinates", [])
                        if len(coords) >= 2:
                            return str(coords[1]), str(coords[0]), feats[0].get("bbox")
            except Exception as e:
                logger.warning(f"Geoapify geocode failed for '{location_str}': {e}")

        # 1. Try Photon (OSM geocoder, cloud-friendly)
        try:
            ph_resp = await client.get(
                "https://photon.komoot.io/api/",
                params={"q": location_str, "limit": 1},
                headers=headers,
                timeout=10.0,
            )
            if ph_resp.is_success:
                feats = ph_resp.json().get("features") or []
                if feats:
                    coords = feats[0].get("geometry", {}).get("coordinates", [])
                    if len(coords) >= 2:
                        return str(coords[1]), str(coords[0]), None
        except Exception as e:
            logger.warning(f"Photon geocode failed for '{location_str}': {e}")

        # 2. Try Nominatim
        try:
            loc_resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": location_str, "format": "jsonv2", "limit": 1},
                headers=headers,
                timeout=10.0,
            )
            if loc_resp.is_success:
                loc_data = loc_resp.json()
                if loc_data:
                    return loc_data[0].get("lat"), loc_data[0].get("lon"), loc_data[0].get("boundingbox")
        except Exception as e:
            logger.warning(f"Nominatim geocode failed for '{location_str}': {e}")

        # 3. Fallback for major cities
        key = location_str.lower().strip()
        if key in known_cities:
            lat, lon = known_cities[key]
            return lat, lon, None
        return None, None, None

    async def _osm_text_search(self, query: str, max_results: int = 20) -> List[PlaceResult]:
        """Free place search fallback using OpenStreetMap (Photon + Nominatim + Overpass API)."""
        client = await self._get_client()
        headers = {"User-Agent": "WTW-Business-Research/1.0 (https://wtw-project.onrender.com)"}
        results: List[PlaceResult] = []
        seen_by_id: Dict[str, PlaceResult] = {}

        def add_result(item: PlaceResult) -> None:
            if not item.place_id or not item.name:
                return
            existing = seen_by_id.get(item.place_id)
            if existing is None:
                seen_by_id[item.place_id] = item
                results.append(item)
            else:
                # Merge richer details (phone, website, email, hours, address) from Overpass/Nominatim
                if not existing.website and item.website:
                    existing.website = item.website
                if not existing.phone and item.phone:
                    existing.phone = item.phone
                if not existing.email and item.email:
                    existing.email = item.email
                if not existing.opening_hours and item.opening_hours:
                    existing.opening_hours = item.opening_hours
                if len(item.formatted_address or "") > len(existing.formatted_address or ""):
                    existing.formatted_address = item.formatted_address

        # 1. Direct Geoapify + Photon + Nominatim search (strip " in " for better geocoder matching)
        search_q = query.replace(" in ", " ") if " in " in query else query
        geo_key = settings.GEOAPIFY_API_KEY
        geoapify_cat_map = {
            "restaurant": "catering.restaurant,catering.cafe,catering.fast_food",
            "hotel": "accommodation.hotel,accommodation.guest_house,accommodation.motel",
            "hospital": "healthcare.hospital,healthcare.clinic_or_praxis,healthcare.pharmacy",
            "education": "education.school,education.college,education.university,education.kindergarten",
            "real estate": "office.estate_agent",
            "computer shop": "commercial.elektronics",
            "pre school": "education.kindergarten,childcare",
            "preschool": "education.kindergarten,childcare",
            "play school": "education.kindergarten,childcare",
        }

        if geo_key and " in " in query:
            kw_part, loc_part = [p.strip() for p in query.split(" in ", 1)]
            kw_cat = geoapify_cat_map.get(kw_part.lower())
            if kw_cat:
                g_lat, g_lon, _ = await self._geocode_location(client, loc_part, headers)
                if g_lat and g_lon:
                    try:
                        gp_resp = await client.get(
                            "https://api.geoapify.com/v2/places",
                            params={
                                "categories": kw_cat,
                                "filter": f"circle:{g_lon},{g_lat},10000",
                                "limit": min(max_results, 100),
                                "apiKey": geo_key,
                            },
                            timeout=15.0,
                        )
                        if gp_resp.is_success:
                            for feat in gp_resp.json().get("features") or []:
                                props = feat.get("properties") or {}
                                raw = (props.get("datasource") or {}).get("raw") or {}
                                contact = props.get("contact") or {}
                                name = props.get("name") or raw.get("name")
                                if not name:
                                    continue
                                osm_id = raw.get("osm_id") or props.get("place_id")
                                osm_t = raw.get("osm_type") or "node"
                                hours = props.get("opening_hours") or raw.get("opening_hours")
                                cats = props.get("categories") or []
                                add_result(
                                    PlaceResult(
                                        place_id=f"osm_{osm_t}_{osm_id}",
                                        name=name,
                                        formatted_address=props.get("formatted") or "",
                                        location={"lat": float(props.get("lat", 0)), "lng": float(props.get("lon", 0))},
                                        types=[cats[-1]] if cats else [],
                                        business_status="OPERATIONAL",
                                        website=props.get("website") or raw.get("website") or raw.get("contact:website"),
                                        phone=contact.get("phone") or raw.get("phone") or raw.get("contact:phone"),
                                        email=contact.get("email") or raw.get("email") or raw.get("contact:email"),
                                        opening_hours={"osm_text": hours} if hours else None,
                                        raw_data=feat,
                                    )
                                )
                    except Exception as e:
                        logger.warning(f"Geoapify places search failed for '{query}': {e}")
            else:
                try:
                    gg_resp = await client.get(
                        "https://api.geoapify.com/v1/geocode/search",
                        params={"text": search_q, "limit": min(max_results, 20), "apiKey": geo_key},
                        timeout=10.0,
                    )
                    if gg_resp.is_success:
                        for feat in gg_resp.json().get("features") or []:
                            props = feat.get("properties") or {}
                            raw = (props.get("datasource") or {}).get("raw") or {}
                            contact = props.get("contact") or {}
                            name = props.get("name") or props.get("address_line1")
                            if not name:
                                continue
                            osm_id = raw.get("osm_id") or props.get("place_id")
                            osm_t = raw.get("osm_type") or "node"
                            hours = props.get("opening_hours") or raw.get("opening_hours")
                            add_result(
                                PlaceResult(
                                    place_id=f"osm_{osm_t}_{osm_id}",
                                    name=name,
                                    formatted_address=props.get("formatted") or "",
                                    location={"lat": float(props.get("lat", 0)), "lng": float(props.get("lon", 0))},
                                    types=[props.get("result_type")] if props.get("result_type") else [],
                                    business_status="OPERATIONAL",
                                    website=props.get("website") or raw.get("website"),
                                    phone=contact.get("phone") or raw.get("phone"),
                                    email=contact.get("email") or raw.get("email"),
                                    opening_hours={"osm_text": hours} if hours else None,
                                    raw_data=feat,
                                )
                            )
                except Exception as e:
                    logger.warning(f"Geoapify text search failed for '{query}': {e}")

        try:
            ph_resp = await client.get(
                "https://photon.komoot.io/api/",
                params={"q": search_q, "limit": min(max_results, 20)},
                headers=headers,
                timeout=10.0,
            )
            if ph_resp.is_success:
                for feat in ph_resp.json().get("features") or []:
                    props = feat.get("properties") or {}
                    coords = feat.get("geometry", {}).get("coordinates", [])
                    name = props.get("name")
                    if not name or len(coords) < 2:
                        continue
                    addr_parts = [
                        props.get("housenumber"),
                        props.get("street"),
                        props.get("district") or props.get("city") or props.get("county"),
                        props.get("state"),
                        props.get("postcode"),
                        props.get("country"),
                    ]
                    osm_t = {"N": "node", "W": "way", "R": "relation"}.get(
                        str(props.get("osm_type", "n")).upper(), str(props.get("osm_type", "node")).lower()
                    )
                    add_result(
                        PlaceResult(
                            place_id=f"osm_{osm_t}_{props.get('osm_id', name)}",
                            name=name,
                            formatted_address=", ".join(str(p) for p in addr_parts if p),
                            location={"lat": float(coords[1]), "lng": float(coords[0])},
                            types=[props.get("osm_value")] if props.get("osm_value") else [],
                            business_status="OPERATIONAL",
                            raw_data=feat,
                        )
                    )
        except Exception as e:
            logger.warning(f"Photon search failed for '{query}': {e}")

        if len(results) < 5:
            try:
                resp = await client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={
                        "q": search_q,
                        "format": "jsonv2",
                        "addressdetails": 1,
                        "extratags": 1,
                        "limit": min(max_results, 20),
                    },
                    headers=headers,
                    timeout=10.0,
                )
                if resp.is_success:
                    for row in resp.json():
                        extratags = row.get("extratags") or {}
                        name = row.get("name") or row.get("display_name", "").split(",")[0].strip()
                        place_type = row.get("type") or row.get("category") or ""
                        osm_hours = extratags.get("opening_hours")
                        osm_t = {"N": "node", "W": "way", "R": "relation"}.get(
                            str(row.get("osm_type", "n")).upper(), str(row.get("osm_type", "node")).lower()
                        )
                        add_result(
                            PlaceResult(
                                place_id=f"osm_{osm_t}_{row.get('osm_id', row.get('place_id'))}",
                                name=name,
                                formatted_address=row.get("display_name", ""),
                                location={
                                    "lat": float(row.get("lat", 0)),
                                    "lng": float(row.get("lon", 0)),
                                },
                                types=[place_type] if place_type else [],
                                business_status="OPERATIONAL",
                                website=extratags.get("website") or extratags.get("contact:website") or extratags.get("url"),
                                phone=extratags.get("phone") or extratags.get("contact:phone") or extratags.get("mobile"),
                                email=extratags.get("email") or extratags.get("contact:email"),
                                opening_hours={"osm_text": osm_hours} if osm_hours else None,
                                raw_data=row,
                            )
                        )
            except Exception as e:
                logger.warning(f"Nominatim search failed for '{query}': {e}")

        # 2. If query is "<keyword> in <location>" and we need category/more places, use Overpass API
        # Skip heavy Overpass scan when Nominatim already found a specific place/area (not a category)
        if " in " in query and len(results) < max_results:
            import re
            keyword, location_str = [p.strip() for p in query.split(" in ", 1)]
            kw_lower = keyword.lower().replace('"', "").strip()
            kw_clean = re.sub(r"['’]s\b", "", kw_lower)
            kw_clean = re.sub(r"[^\w\s]", " ", kw_clean)
            kw_flex = r"[\s\-']*".join(kw_clean.split())
            osm_tag_map = {
                "restaurant": ('["amenity"~"restaurant|cafe|fast_food"]', kw_flex),
                "hotel": ('["tourism"~"hotel|guest_house|motel|hostel"]', kw_flex),
                "hospital": ('["amenity"~"hospital|clinic|doctors|pharmacy"]', kw_flex),
                "education": ('["amenity"~"school|college|university|library|kindergarten"]', kw_flex),
                "real estate": ('["office"~"estate_agent|real_estate"]', kw_flex),
                "computer shop": ('["shop"~"computer|electronics|mobile_phone"]', kw_flex),
                "pre school": ('["amenity"~"kindergarten|childcare|school"]', f"{kw_flex}|kindergarten|play[\\\\s\\\\-]*school|nursery|montessori"),
                "preschool": ('["amenity"~"kindergarten|childcare|school"]', f"{kw_flex}|kindergarten|play[\\\\s\\\\-]*school|nursery|montessori"),
                "play school": ('["amenity"~"kindergarten|childcare|school"]', f"{kw_flex}|kindergarten|pre[\\\\s\\\\-]*school|nursery|montessori"),
            }
            if len(results) >= 10 and kw_lower not in osm_tag_map:
                return results[:max_results]
            try:
                loc_lat, loc_lon, bbox = await self._geocode_location(client, location_str, headers)
                if loc_lat or bbox:
                    area_filter = None
                    if loc_lat and loc_lon:
                        # 10km radius around the target place/city to collect up to ~100 places
                        area_filter = f"around:10000,{loc_lat},{loc_lon}"
                    elif bbox and len(bbox) == 4:
                        south, north, west, east = bbox
                        area_filter = f"{south},{west},{north},{east}"

                    if area_filter:
                        if kw_lower in osm_tag_map:
                            tag_filter, name_pattern = osm_tag_map[kw_lower]
                            overpass_query = (
                                f'[out:json][timeout:15];'
                                f'(nwr{tag_filter}({area_filter});'
                                f'nwr["name"~"{name_pattern}",i]({area_filter}););'
                                f'out center {max_results};'
                            )
                        else:
                            overpass_query = (
                                f'[out:json][timeout:15];'
                                f'nwr["name"~"{kw_flex}",i]({area_filter});'
                                f'out center {max_results};'
                            )

                        ov_data = None
                        for ov_url in (
                            "https://overpass-api.de/api/interpreter",
                            "https://overpass.kumi.systems/api/interpreter",
                            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                        ):
                            try:
                                ov_resp = await client.post(
                                    ov_url,
                                    data={"data": overpass_query},
                                    headers={**headers, "Accept": "application/json, */*"},
                                    timeout=12.0,
                                )
                                if ov_resp.is_success:
                                    ov_data = ov_resp.json()
                                    break
                            except Exception as ov_err:
                                logger.warning(f"Overpass mirror {ov_url} failed: {ov_err}")

                        if ov_data:
                            for el in ov_data.get("elements", []):
                                tags = el.get("tags") or {}
                                name = tags.get("name")
                                if not name:
                                    continue
                                center = el.get("center") or {}
                                lat = el.get("lat", center.get("lat", 0))
                                lon = el.get("lon", center.get("lon", 0))
                                addr_parts = [
                                    tags.get("addr:housenumber"),
                                    tags.get("addr:street"),
                                    tags.get("addr:suburb") or tags.get("addr:city") or location_str,
                                    tags.get("addr:postcode"),
                                ]
                                formatted_addr = ", ".join(p for p in addr_parts if p)
                                ptype = tags.get("amenity") or tags.get("shop") or tags.get("tourism") or tags.get("office") or ""
                                osm_hours = tags.get("opening_hours")
                                add_result(
                                    PlaceResult(
                                        place_id=f"osm_{el.get('type', 'node')}_{el.get('id')}",
                                        name=name,
                                        formatted_address=formatted_addr,
                                        location={"lat": float(lat), "lng": float(lon)},
                                        types=[ptype] if ptype else [],
                                        business_status="OPERATIONAL",
                                        website=tags.get("website") or tags.get("contact:website") or tags.get("url"),
                                        phone=tags.get("phone") or tags.get("contact:phone") or tags.get("mobile"),
                                        email=tags.get("email") or tags.get("contact:email"),
                                        opening_hours={"osm_text": osm_hours} if osm_hours else None,
                                        raw_data=el,
                                    )
                                )
                                if len(results) >= max_results:
                                    break
            except Exception as e:
                logger.warning(f"Overpass search failed for '{query}': {e}")

        return results[:max_results]

    async def nearby_search(
        self,
        location: Dict[str, float],
        radius: float = 50000,
        included_types: Optional[List[str]] = None,
        excluded_types: Optional[List[str]] = None,
        max_results: int = 20,
        language_code: str = "en",
    ) -> List[PlaceResult]:
        """
        Perform nearby search for places.

        Args:
            location: Center point (lat, lng)
            radius: Search radius in meters (max 50000)
            included_types: Place types to include
            excluded_types: Place types to exclude
            max_results: Maximum results
            language_code: Language code

        Returns:
            List of PlaceResult objects
        """
        field_mask = (
            "places.id,places.displayName,places.formattedAddress,places.location,"
            "places.rating,places.userRatingCount,places.types,places.businessStatus,"
            "places.priceLevel,places.websiteUri,places.nationalPhoneNumber,"
            "places.regularOpeningHours,places.photos"
        )

        data = {
            "locationRestriction": {
                "circle": {
                    "center": {"latitude": location["lat"], "longitude": location["lng"]},
                    "radius": min(radius, 50000),
                }
            },
            "maxResultCount": min(max_results, 20),
            "languageCode": language_code,
        }

        if included_types:
            data["includedTypes"] = included_types
        if excluded_types:
            data["excludedTypes"] = excluded_types

        response = await self._make_request("POST", "/places:searchNearby", data=data, field_mask=field_mask)

        places = response.get("places", [])
        return [self._parse_place(place) for place in places]

    async def get_place_details(
        self,
        place_id: str,
        language_code: str = "en",
    ) -> Optional[PlaceResult]:
        """
        Get detailed information for a place.

        Args:
            place_id: Google Place ID
            language_code: Language code

        Returns:
            PlaceResult object or None
        """
        field_mask = (
            "id,displayName,formattedAddress,location,rating,userRatingCount,types,"
            "businessStatus,priceLevel,websiteUri,nationalPhoneNumber,"
            "regularOpeningHours,photos,addressComponents,plusCode"
        )

        params = {"languageCode": language_code}

        response = await self._make_request(
            "GET",
            f"/places/{place_id}",
            params=params,
            field_mask=field_mask,
        )

        return self._parse_place(response)

    async def get_place_details_batch(
        self,
        place_ids: List[str],
        language_code: str = "en",
    ) -> List[PlaceResult]:
        """
        Get details for multiple places.

        Note: New Places API doesn't have batch endpoint, so we make concurrent requests.
        """
        semaphore = asyncio.Semaphore(settings.DEFAULT_MAX_CONCURRENT_REQUESTS)

        async def fetch_one(pid: str) -> Optional[PlaceResult]:
            async with semaphore:
                try:
                    return await self.get_place_details(pid, language_code)
                except Exception as e:
                    logger.error(f"Failed to get details for {pid}: {e}")
                    return None

        tasks = [fetch_one(pid) for pid in place_ids]
        results = await asyncio.gather(*tasks)
        return [r for r in results if r is not None]

    def _parse_place(self, place: Dict) -> PlaceResult:
        """Parse raw place data into PlaceResult."""
        location = place.get("location", {})
        display_name = place.get("displayName", {})

        return PlaceResult(
            place_id=place.get("id", ""),
            name=display_name.get("text", "") if isinstance(display_name, dict) else str(display_name),
            formatted_address=place.get("formattedAddress", ""),
            location={"lat": location.get("latitude", 0), "lng": location.get("longitude", 0)},
            rating=place.get("rating"),
            user_ratings_total=place.get("userRatingCount"),
            types=place.get("types", []),
            business_status=place.get("businessStatus"),
            price_level=place.get("priceLevel"),
            website=place.get("websiteUri"),
            phone=place.get("nationalPhoneNumber"),
            opening_hours=place.get("regularOpeningHours"),
            photos=place.get("photos", []),
            raw_data=place,
        )

    def format_opening_hours(self, hours_data: Optional[Dict]) -> Optional[str]:
        """Format opening hours for display."""
        if not hours_data:
            return None

        if hours_data.get("osm_text"):
            return hours_data["osm_text"]

        if hours_data.get("weekdayDescriptions"):
            return "; ".join(hours_data["weekdayDescriptions"])

        periods = hours_data.get("periods", [])
        if not periods:
            return None

        day_names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        result = []

        for period in periods:
            open_info = period.get("open", {})
            close_info = period.get("close", {})

            open_day = open_info.get("day", 0)
            open_time = open_info.get("hour", 0) * 100 + open_info.get("minute", 0)
            close_time = close_info.get("hour", 0) * 100 + close_info.get("minute", 0)

            if open_day < 7:
                day_name = day_names[open_day]
                open_str = f"{open_time // 100:02d}:{open_time % 100:02d}"
                close_str = f"{close_time // 100:02d}:{close_time % 100:02d}"
                result.append(f"{day_name}: {open_str} - {close_str}")

        return "; ".join(result) if result else None


# Place type mappings for common categories
PLACE_TYPE_MAPPINGS = {
    "restaurant": ["restaurant", "food", "meal_takeaway", "meal_delivery"],
    "hospital": ["hospital", "health", "doctor", "clinic", "pharmacy"],
    "education": ["school", "university", "college", "library", "training"],
    "real_estate": ["real_estate_agency", "property_management"],
    "computer_shop": ["electronics_store", "computer_store", "mobile_phone_shop"],
    "retail": ["store", "shopping_mall", "department_store", "supermarket"],
    "automotive": ["car_dealer", "car_repair", "gas_station", "parking"],
    "finance": ["bank", "atm", "insurance_agency", "accounting"],
    "beauty": ["beauty_salon", "hair_care", "spa"],
    "lodging": ["lodging", "hotel", "motel", "campground"],
    "tourism": ["tourist_attraction", "museum", "park", "zoo"],
}

def get_place_types_for_category(category: str) -> List[str]:
    """Get place types for a business category."""
    return PLACE_TYPE_MAPPINGS.get(category.lower(), [category.lower()])