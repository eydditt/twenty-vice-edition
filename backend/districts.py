from dataclasses import dataclass


@dataclass(frozen=True)
class District:
    id: str
    level: int
    name: str
    description: str


CAMPAIGN_NAME = "VICE CITY CAMPAIGN"
COMPLETION_TITLE = "Vice Legend"
DISTRICTS = (
    District("ocean-drive", 1, "Ocean Drive", "Follow the beachfront road past the Art Deco hotels."),
    District("neon-downtown", 2, "Neon Downtown", "Search the illuminated streets beneath the high-rises."),
    District("vice-marina", 3, "Vice Marina", "Follow the waterfront walkways to the yacht slips."),
    District("little-havana", 4, "Little Havana", "Look for the Informant among the neighborhood courtyards."),
    District("midnight-district", 5, "Midnight District", "Trace the neon signs through the after-hours alleys."),
    District("southside-docks", 6, "Southside Docks", "Navigate the container lanes beside the harbor."),
    District("the-wetlands", 7, "The Wetlands", "Cross the boardwalks above the tropical waterways."),
    District("millionaires-island", 8, "Millionaire's Island", "Explore the gardens and private estate roads."),
    District("blacksite-09", 9, "Blacksite 09", "Find the Informant inside the intelligence facility."),
    District("vice-tower", 10, "Vice Tower", "Solve the final mystery overlooking the city."),
)
