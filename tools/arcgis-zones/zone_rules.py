# -*- coding: utf-8 -*-
"""
The HPAI zones tool's rules, in plain Python (no ArcGIS): reading the agreed HPAI table, active or closed on a date,
the zones around each case, the cases table's rows and the check printed at the end. HPAI_Zones.pyt wraps them for
ArcGIS Pro; WSDA's tests run them on made-up tables.

The rules are the Emergency dashboard's, written again in Python, so both always agree:
    site/emergency/rules.js    readPositives (the columns), dateOf (the dates), isPast (active or closed), kindOf
    site/emergency/report.js   figures (rows detected after the date left out; the counties; the same map point)
    site/shared/proximity.js   destination and circle (the zones' shapes: 360 points on a sphere of 6,378,137 m)
and the HPAI update's counting rules. Where the tool differs, it says so below: a point with a minus sign missing or
extra, or a coordinate of exactly 0, gets no zones here, as on the dashboard.

Premises, Address and City are never kept, written or shown: the reader keeps only the columns named in COLUMNS, and
skips any column whose name has "address", "location", "street" or "premise" in it, as the dashboard does. (Every cell
of a row is only tested for a stray quote mark, never kept.)

The agreed choices:
every case with a map point gets its zones; the public sees only the animals in PUBLIC_ANIMALS (birds): at
each map point one set (Online_Live 'Yes'), among the cases there of an animal the public sees, the latest active
case's, or with none active the latest closed case's (a point with no such case shows nothing), and the cases table
holds only the rows of an animal the public sees; each zone's Animal says its case's kinds (a blank Species is birds),
for staff; closed sites keep their zones; coordinates that cannot be used are named so staff can fix them.
"""

import csv
import io
import math
import re
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

# ---- The table's columns (types/hpai.js and rules.js COLUMNS; the first name found wins, any capitals) ----------
COLUMNS = {
    'case_id': ['Case ID', 'AnimalDiseaseReportId'],
    'confirmed': ['Confirmed Diagnosis'],
    'reported': ['Date Reported', 'Detection Date'],
    'close_date': ['Close Date'],
    'release': ['Quarantine Release'],
    'quarantine_status': ['Quarantine Status'],
    'status': ['Status', 'Surveillance Closed'],
    'county': ['County'],
    'state': ['State'],
    'lat': ['Case Lat', 'Lat', 'Latitude', 'Y'],
    'lon': ['Case Long', 'Long', 'Lon', 'Lng', 'Longitude', 'X'],
    'flock_type': ['Flock/Herd Type'],
    'inventory': ['Flock/Herd Inventory'],
    'species': ['Species', 'Species Group'],
    'production_type': ['Production Type'],   # read only to check a blank Species (never written or shown)
}
PRIVATE = re.compile(r'address|location|street|premise', re.I)
NEVER_READ = re.compile(r'address|location|street|premise|^\s*city\s*$', re.I)
CLOSED_WORDS = ('closed', 'yes', 'y', 'true', '1')

# The cases table: these eleven fields only, in this order (what the public cases table holds; Quarantine Status and
# State). The second name is the
# field's name in ArcGIS (a CSV's header as ArcGIS Online names it, and the starter file's).
CASE_FIELDS = [
    ('Confirmed Diagnosis', 'Confirmed_Diagnosis', 'DATE'),
    ('Date Reported', 'Date_Reported', 'DATE'),
    ('Close Date', 'Close_Date', 'DATE'),
    ('Quarantine Release', 'Quarantine_Release', 'DATE'),
    ('Quarantine Status', 'Quarantine_Status', 'TEXT'),
    ('Status', 'Status', 'TEXT'),
    ('County', 'County', 'TEXT'),
    ('State', 'State', 'TEXT'),
    ('Flock/Herd Type', 'Flock_Herd_Type', 'TEXT'),
    ('Flock/Herd Inventory', 'Flock_Herd_Inventory', 'LONG'),
    ('Species', 'Species', 'TEXT'),
]

# The zones layer: today's field names, so today's pop-up settings can be copied, without PremiseLoc, Latitude and
# Longitude (the shape is the location). (name, type, length)
ZONE_FIELDS = [
    ('Zone_Type', 'TEXT', 20),
    ('Closed_Site', 'TEXT', 3),
    ('Online_Live', 'TEXT', 3),
    ('Statement1', 'TEXT', 1000),
    ('Statement2', 'TEXT', 1000),
    ('StmtOther', 'TEXT', 1000),
    ('County', 'TEXT', 50),
    ('Animal', 'TEXT', 100),   # the kinds of animal, for staff (the public view leaves it out)
]
# Fields ArcGIS adds by itself, never checked.
SYSTEM_FIELDS = {'objectid', 'fid', 'oid', 'shape', 'shape_length', 'shape_area', 'shape__length', 'shape__area',
                 'globalid', 'creationdate', 'creator', 'editdate', 'editor'}
# Fields only today's public zones layer has: a layer with any of them is today's, and the tool never writes to it.
TODAYS_FIELDS = {'premiseloc', 'latitude', 'longitude', 'onlinelive', 'closed', 'statement_other'}

ZONE_INFECTION = 'Infection Zone'
ZONE_CONTROL = 'Control Zone'
INFECTION_KM = 3
CONTROL_KM = 10

# The notices, copied unchanged from the inherited tool (HPAI_Mapping_Tools/ArcGIS/HPAI_Mapping_Tools.pyt,
# STATEMENT_ACTIVE and STATEMENT_CLOSED), now written whole: Statement1 is 302 characters.
STATEMENT_OPEN = (
    'You are in a surveillance zone! You can help us close the outbreak by '
    'filling out this survey or calling the number below to let us know your '
    'birds are healthy, fill out this <a href=https://arcg.is/0H4SPm '
    'target="_top">surveillance form</a> or call 1-866-414-0552 to speak to '
    'one of our veterinarians.',
    'To find out more about what it means to be in a surveillance zone, visit '
    'our <a href=https://agr.wa.gov/departments/animals-livestock-and-pets/'
    'avian-health/avian-influenza target="_top">avian influenza webpage.</a>'
)
STATEMENT_CLOSED = ('This site is closed and is no longer under surveillance', None)
# A case outside Washington whose zones reach into it: Statement1 starts with
# where the case is (its State's name; "outside Washington" alone when the State is not given).
OUTSIDE_NOTICE = 'This area is around a case in {place}, outside Washington. '
OUTSIDE_NOTICE_UNNAMED = 'This area is around a case outside Washington. '
LONGEST_PLACE = 'Newfoundland and Labrador'

# Washington's bounding box (rules.js WA): a pair inside it the other way round is reported as swapped.
WA_BOX = {'south': 45.5, 'north': 49.1, 'west': -124.9, 'east': -116.9}
WA_COUNTIES = ['Adams', 'Asotin', 'Benton', 'Chelan', 'Clallam', 'Clark', 'Columbia', 'Cowlitz', 'Douglas', 'Ferry',
               'Franklin', 'Garfield', 'Grant', 'Grays Harbor', 'Island', 'Jefferson', 'King', 'Kitsap', 'Kittitas',
               'Klickitat', 'Lewis', 'Lincoln', 'Mason', 'Okanogan', 'Pacific', 'Pend Oreille', 'Pierce', 'San Juan',
               'Skagit', 'Skamania', 'Snohomish', 'Spokane', 'Stevens', 'Thurston', 'Wahkiakum', 'Walla Walla',
               'Whatcom', 'Whitman', 'Yakima']
COUNTY_NOT_GIVEN = 'county not given'
# The State column's words for Washington (any capitals, spaces as one).
WA_STATE = ('wa', 'washington', 'washington state')

# ---- Washington or not (site/emergency/rules.js placeOf) ------------------------------------------------------------
# The places a State may name outside Washington (rules.js PLACES; the tests check they match), by code or name.
PLACES = [('AL', 'Alabama'), ('AK', 'Alaska'), ('AZ', 'Arizona'), ('AR', 'Arkansas'), ('CA', 'California'),
          ('CO', 'Colorado'), ('CT', 'Connecticut'), ('DE', 'Delaware'), ('FL', 'Florida'), ('GA', 'Georgia'),
          ('HI', 'Hawaii'), ('ID', 'Idaho'), ('IL', 'Illinois'), ('IN', 'Indiana'), ('IA', 'Iowa'), ('KS', 'Kansas'),
          ('KY', 'Kentucky'), ('LA', 'Louisiana'), ('ME', 'Maine'), ('MD', 'Maryland'), ('MA', 'Massachusetts'),
          ('MI', 'Michigan'), ('MN', 'Minnesota'), ('MS', 'Mississippi'), ('MO', 'Missouri'), ('MT', 'Montana'),
          ('NE', 'Nebraska'), ('NV', 'Nevada'), ('NH', 'New Hampshire'), ('NJ', 'New Jersey'), ('NM', 'New Mexico'),
          ('NY', 'New York'), ('NC', 'North Carolina'), ('ND', 'North Dakota'), ('OH', 'Ohio'), ('OK', 'Oklahoma'),
          ('OR', 'Oregon'), ('PA', 'Pennsylvania'), ('RI', 'Rhode Island'), ('SC', 'South Carolina'),
          ('SD', 'South Dakota'), ('TN', 'Tennessee'), ('TX', 'Texas'), ('UT', 'Utah'), ('VT', 'Vermont'),
          ('VA', 'Virginia'), ('WV', 'West Virginia'), ('WI', 'Wisconsin'), ('WY', 'Wyoming'),
          ('DC', 'District of Columbia'), ('AS', 'American Samoa'), ('GU', 'Guam'), ('MP', 'Northern Mariana Islands'),
          ('PR', 'Puerto Rico'), ('VI', 'U.S. Virgin Islands'), ('AB', 'Alberta'), ('BC', 'British Columbia'),
          ('MB', 'Manitoba'), ('NB', 'New Brunswick'), ('NL', 'Newfoundland and Labrador'), ('NS', 'Nova Scotia'),
          ('NT', 'Northwest Territories'), ('NU', 'Nunavut'), ('ON', 'Ontario'), ('PE', 'Prince Edward Island'),
          ('QC', 'Quebec'), ('SK', 'Saskatchewan'), ('YT', 'Yukon')]
PLACE_NAMES = dict([(k.lower(), n) for k, n in PLACES] + [(n.lower(), n) for _, n in PLACES])
OUTSIDE_WA = 'Outside Washington'
# Washington's outline, 2 km wider than its counties (the dashboard's nearest-county rule, NEAR_KM) and simplified to
# about 300 m, made once from the dashboard's county shapes (site/geo/wa-counties.js, the U.S. Census Bureau's): the
# dashboard places a row by its point in a county; the tool, without the county shapes, by this outline, so a point
# within about 300 m of that line may be placed otherwise. Rings of "lon lat" pairs, ";" between points, "|" between
# rings.
WA_OUTLINE_TEXT = (
    '-124.7422 48.1368;-124.7598 48.1385;-124.7765 48.1479;-124.7896 48.1794;-124.773 48.1939;-124.7557 48.1947;-12'
    '4.7395 48.1899;-124.7255 48.1975;-124.7177 48.2152;-124.7323 48.2435;-124.7213 48.2581;-124.709 48.2644;-124.7'
    '126 48.2916;-124.7038 48.3071;-124.6901 48.3146;-124.691 48.3209;-124.7171 48.3331;-124.7722 48.3859;-124.7658'
    ' 48.4046;-124.7379 48.4136;-124.7047 48.4058;-124.676 48.4094;-124.6178 48.4016;-124.5909 48.4033;-124.5698 48'
    '.3874;-124.5485 48.3823;-124.5283 48.3673;-124.4809 48.3522;-124.3794 48.3034;-124.3487 48.3041;-124.3246 48.2'
    '923;-124.2857 48.2838;-124.2733 48.2747;-124.2551 48.2825;-124.2274 48.2788;-124.12 48.2387;-124.0869 48.2319;'
    '-124.0762 48.2224;-124.0762 48.2112;-124.0476 48.2023;-124.0367 48.1938;-123.9912 48.1894;-123.9737 48.1824;-1'
    '23.9428 48.1843;-123.9221 48.178;-123.8764 48.1784;-123.8552 48.1727;-123.825 48.1791;-123.8054 48.1732;-123.7'
    '062 48.1854;-123.6412 48.1736;-123.612 48.157;-123.5937 48.154;-123.5822 48.1632;-123.5522 48.1694;-123.5263 4'
    '8.1635;-123.5049 48.1499;-123.4438 48.1598;-123.3977 48.1589;-123.3766 48.1489;-123.3753 48.1325;-123.3436 48.'
    '1355;-123.3272 48.1312;-123.2904 48.139;-123.2498 48.1349;-123.16 48.1908;-123.0985 48.2028;-123.0808 48.1966;'
    '-123.0731 48.1846;-123.0801 48.171;-123.0981 48.1638;-123.0688 48.1417;-123.0457 48.1321;-123.0218 48.1042;-12'
    '2.9679 48.115;-122.9667 48.1319;-122.9389 48.1496;-122.9223 48.1504;-122.8979 48.1436;-122.8832 48.1298;-122.8'
    '464 48.1536;-122.7867 48.1608;-122.7429 48.1606;-122.7288 48.1496;-122.7324 48.1325;-122.7221 48.1158;-122.684'
    '5 48.1202;-122.6696 48.1146;-122.6616 48.106;-122.666 48.0893;-122.6571 48.0489;-122.6429 48.0355;-122.6441 48'
    '.0146;-122.6537 48.0036;-122.687 47.9909;-122.6682 47.9871;-122.6553 47.9765;-122.6495 47.9602;-122.6526 47.94'
    '91;-122.6419 47.9457;-122.6218 47.9575;-122.5957 47.9576;-122.5816 47.9505;-122.5761 47.9383;-122.5385 47.9356'
    ';-122.5106 47.9274;-122.4998 47.9176;-122.5003 47.9054;-122.4862 47.8848;-122.4797 47.8372;-122.4564 47.8193;-'
    '122.4635 47.7937;-122.4463 47.772;-122.4437 47.7576;-122.4473 47.7428;-122.4605 47.7321;-122.5008 47.7253;-122'
    '.4881 47.7181;-122.4786 47.7029;-122.4816 47.6761;-122.4712 47.662;-122.4779 47.6499;-122.4625 47.6335;-122.47'
    '22 47.6026;-122.4591 47.5961;-122.4534 47.5864;-122.4606 47.5711;-122.4842 47.5627;-122.4581 47.5525;-122.453 '
    '47.5421;-122.4586 47.5268;-122.4276 47.5099;-122.4309 47.4924;-122.4073 47.4698;-122.4138 47.4531;-122.4046 47'
    '.4183;-122.3735 47.4109;-122.3788 47.4295;-122.3998 47.4365;-122.4084 47.445;-122.4084 47.4561;-122.3966 47.46'
    '61;-122.3915 47.482;-122.4079 47.4915;-122.4233 47.5105;-122.4257 47.5483;-122.4476 47.5745;-122.4413 47.5877;'
    '-122.3993 47.6117;-122.4348 47.6281;-122.4636 47.6617;-122.4568 47.6737;-122.4341 47.6838;-122.4256 47.7077;-1'
    '22.4029 47.7224;-122.4084 47.7532;-122.4234 47.7771;-122.4219 47.81;-122.3618 47.8577;-122.3551 47.8959;-122.3'
    '683 47.888;-122.383 47.8861;-122.448 47.9009;-122.4707 47.9241;-122.4676 47.9488;-122.4889 47.9708;-122.5076 4'
    '7.9575;-122.5396 47.9499;-122.5537 47.9498;-122.5668 47.9552;-122.5787 47.9718;-122.5712 47.9897;-122.5998 47.'
    '9971;-122.6336 48.0273;-122.6324 48.0374;-122.6208 48.0486;-122.6408 48.0714;-122.6256 48.1124;-122.6345 48.14'
    '49;-122.648 48.1453;-122.6739 48.1362;-122.695 48.1404;-122.7044 48.1482;-122.7134 48.1694;-122.7811 48.202;-1'
    '22.7965 48.2212;-122.7772 48.2674;-122.7555 48.2889;-122.7464 48.3128;-122.6984 48.3621;-122.6919 48.3769;-122'
    '.6896 48.4085;-122.6999 48.4193;-122.7059 48.4403;-122.7221 48.4449;-122.7365 48.4564;-122.7407 48.4774;-122.7'
    '229 48.5093;-122.7014 48.5232;-122.737 48.5255;-122.7472 48.5334;-122.7493 48.5428;-122.7613 48.5336;-122.7447'
    ' 48.5195;-122.7428 48.5057;-122.751 48.4949;-122.7714 48.4898;-122.7876 48.4781;-122.7871 48.466;-122.7737 48.'
    '4508;-122.7739 48.4301;-122.7809 48.4151;-122.804 48.4039;-122.8909 48.4012;-122.9122 48.4069;-122.9222 48.419'
    '3;-122.9417 48.4223;-122.9537 48.4331;-123.0479 48.4415;-123.089 48.4639;-123.1045 48.4657;-123.1489 48.4838;-'
    '123.1732 48.5036;-123.1888 48.5243;-123.2037 48.5687;-123.2237 48.5774;-123.2304 48.5944;-123.2189 48.6172;-12'
    '3.1878 48.6392;-123.2366 48.6566;-123.2645 48.6806;-123.2635 48.6942;-123.2541 48.7033;-123.2125 48.7078;-123.'
    '1579 48.696;-123.1017 48.6623;-123.0812 48.6675;-123.064 48.6649;-123.0699 48.6807;-123.0906 48.6868;-123.0983'
    ' 48.7004;-123.0903 48.7121;-123.0682 48.7198;-123.0658 48.7381;-123.0549 48.7476;-123.0255 48.7505;-122.9937 4'
    '8.7368;-122.9821 48.7252;-122.9788 48.7101;-122.9756 48.721;-122.9644 48.7282;-122.9154 48.732;-122.942 48.744'
    '7;-122.9468 48.7631;-122.9789 48.7671;-122.9954 48.7766;-122.9956 48.7953;-122.9743 48.8062;-122.9355 48.8037;'
    '-122.9213 48.7972;-122.9149 48.7877;-122.8761 48.783;-122.8652 48.7755;-122.8608 48.7638;-122.838 48.7674;-122'
    '.8103 48.7604;-122.8011 48.7431;-122.8155 48.7288;-122.8395 48.7259;-122.8686 48.7352;-122.881 48.7307;-122.80'
    '24 48.7066;-122.778 48.7241;-122.763 48.7259;-122.7491 48.7223;-122.7419 48.7536;-122.7314 48.7634;-122.7111 4'
    '8.7664;-122.6889 48.7591;-122.6825 48.7746;-122.7117 48.7686;-122.7354 48.7801;-122.7423 48.8398;-122.7662 48.'
    '8486;-122.8182 48.8858;-122.8161 48.9039;-122.7932 48.9141;-122.8335 48.9242;-122.8484 48.9377;-122.8405 48.96'
    '54;-122.7705 49.0184;-122.0983 49.0201;-121.7511 49.0154;-120.0013 49.0174;-118.5037 49.0183;-117.0213 49.0156'
    ';-117.0095 49.009;-117.005 48.9992;-117.016 47.7606;-117.0138 46.4313;-117.0087 46.418;-117.0222 46.374;-117.0'
    '368 46.3598;-117.0186 46.3562;-117.0044 46.3479;-116.9972 46.3234;-116.9633 46.3045;-116.9587 46.2934;-116.961'
    '9 46.2813;-116.9431 46.2643;-116.9297 46.2337;-116.9382 46.2087;-116.8967 46.1721;-116.8982 46.1548;-116.9093 '
    '46.1453;-116.9095 46.1331;-116.9252 46.1162;-116.9389 46.088;-116.9198 46.0693;-116.917 46.0559;-116.9072 46.0'
    '454;-116.8907 45.999;-116.8925 45.988;-116.902 45.9803;-116.9159 45.9774;-117.3537 45.9784;-118.9738 45.9821;-'
    '119.0132 45.9539;-119.1217 45.9151;-119.1973 45.9099;-119.2594 45.9215;-119.3158 45.9157;-119.36 45.9039;-119.'
    '4442 45.8996;-119.4873 45.8883;-119.5325 45.8915;-119.5742 45.9062;-119.5879 45.9034;-119.6595 45.8404;-119.77'
    '02 45.8277;-119.8007 45.8293;-119.9025 45.8105;-119.9585 45.8068;-120.0602 45.7686;-120.132 45.7562;-120.1535 '
    '45.748;-120.1914 45.7141;-120.2041 45.7086;-120.2779 45.7035;-120.3994 45.6815;-120.4841 45.6765;-120.5216 45.'
    '6858;-120.5742 45.723;-120.5955 45.7285;-120.627 45.728;-120.6777 45.6998;-120.7798 45.6694;-120.8418 45.6557;'
    '-120.886 45.6262;-120.9196 45.6226;-120.9513 45.6377;-120.9825 45.6304;-121.0096 45.6349;-121.0612 45.6344;-12'
    '1.0711 45.6321;-121.0914 45.6178;-121.0973 45.6066;-121.1166 45.5953;-121.1426 45.59;-121.1846 45.5885;-121.19'
    '93 45.5921;-121.2207 45.6105;-121.225 45.6441;-121.2336 45.6561;-121.298 45.6707;-121.3237 45.6835;-121.3656 4'
    '5.6854;-121.3967 45.6752;-121.4279 45.6762;-121.4735 45.685;-121.5104 45.7042;-121.5323 45.7078;-121.6247 45.6'
    '872;-121.6639 45.687;-121.7036 45.677;-121.7383 45.6762;-121.81 45.688;-121.8537 45.6775;-121.8753 45.6635;-12'
    '1.8916 45.6407;-121.9253 45.6276;-121.9395 45.6263;-121.9707 45.607;-122.0329 45.5933;-122.0935 45.5665;-122.1'
    '117 45.5634;-122.1404 45.5661;-122.1704 45.5614;-122.1892 45.5484;-122.2625 45.5261;-122.298 45.5257;-122.3399'
    ' 45.5312;-122.3689 45.5543;-122.3823 45.5574;-122.4042 45.5502;-122.4444 45.5461;-122.4892 45.5631;-122.5569 4'
    '5.5798;-122.6067 45.5898;-122.653 45.5929;-122.6871 45.6022;-122.7263 45.6217;-122.7509 45.6285;-122.7867 45.6'
    '49;-122.8002 45.6808;-122.7859 45.7363;-122.787 45.7565;-122.7934 45.7734;-122.8209 45.8068;-122.8214 45.8276;'
    '-122.8114 45.8476;-122.8109 45.8632;-122.8367 45.9088;-122.8324 45.9324;-122.8381 45.953;-122.8606 45.9726;-12'
    '2.8785 46.0049;-122.9011 46.0231;-122.9093 46.0542;-122.9227 46.0702;-122.978 46.0903;-123.0204 46.1196;-123.0'
    '552 46.1312;-123.1278 46.168;-123.1615 46.1705;-123.2733 46.1275;-123.3809 46.1296;-123.4073 46.1408;-123.4532'
    ' 46.1724;-123.4539 46.2242;-123.4871 46.2516;-123.5474 46.2411;-123.6159 46.2421;-123.6738 46.2491;-123.7005 4'
    '6.2623;-123.7058 46.28;-123.7588 46.2564;-123.7812 46.2571;-123.7939 46.2623;-123.8311 46.245;-123.8557 46.227'
    ';-123.8765 46.2218;-123.9182 46.2286;-123.9396 46.2379;-123.9695 46.2604;-123.9968 46.2924;-124.0083 46.2959;-'
    '124.0162 46.2896;-124.0185 46.2685;-124.0308 46.2598;-124.0765 46.2535;-124.1003 46.2634;-124.1057 46.3014;-12'
    '4.0904 46.3295;-124.0834 46.4096;-124.0831 46.4929;-124.0943 46.6364;-124.0845 46.6527;-124.0632 46.6629;-124.'
    '0391 46.6615;-124.0144 46.6468;-124.0081 46.6296;-124.0191 46.6164;-123.9975 46.5838;-123.9977 46.5139;-123.97'
    '48 46.5155;-123.9548 46.504;-123.9449 46.5222;-123.9238 46.5309;-123.9236 46.5388;-123.946 46.5622;-123.9514 4'
    '6.5791;-123.9738 46.5937;-123.983 46.6062;-123.9861 46.6403;-123.977 46.6504;-123.9469 46.6613;-123.9482 46.67'
    '81;-123.9342 46.6913;-123.8824 46.7122;-123.8922 46.7162;-123.9062 46.7094;-123.9409 46.7073;-123.9465 46.6939'
    ';-123.9667 46.686;-124.0037 46.6883;-124.0747 46.7164;-124.0946 46.7196;-124.1209 46.7397;-124.1272 46.808;-12'
    '4.1635 46.9104;-124.187 46.9117;-124.1998 46.9244;-124.1954 46.9945;-124.1998 47.0652;-124.211 47.1339;-124.23'
    '47 47.214;-124.2607 47.2797;-124.2664 47.2847;-124.2835 47.285;-124.2996 47.2927;-124.3206 47.3362;-124.3371 4'
    '7.3422;-124.345 47.3511;-124.3641 47.4093;-124.3715 47.4869;-124.3924 47.5792;-124.4212 47.6596;-124.4379 47.6'
    '866;-124.4504 47.7324;-124.4719 47.7479;-124.5008 47.756;-124.5052 47.779;-124.523 47.7826;-124.5341 47.7917;-'
    '124.531 47.8094;-124.5614 47.8225;-124.5842 47.8502;-124.5933 47.8547;-124.6268 47.8574;-124.6558 47.8874;-124'
    '.6758 47.8976;-124.6786 47.913;-124.6687 47.9242;-124.7022 47.9626;-124.6987 47.981;-124.7062 47.998;-124.7091'
    ' 48.0348;-124.7233 48.0675;-124.7194 48.1068;-124.7354 48.1176;-124.7422 48.1368|-122.8444 48.299;-122.8649 48'
    '.305;-122.8722 48.3186;-122.8608 48.3346;-122.8391 48.3393;-122.8174 48.3311;-122.8113 48.3175;-122.8238 48.30'
    '35;-122.8444 48.299|-123.1161 49.0084;-123.1018 49.0184;-123.0285 49.0195;-123.0105 49.0096;-122.9951 48.9821;'
    '-122.9953 48.9721;-123.0185 48.9569;-123.0446 48.9587;-123.0909 48.9541;-123.1095 48.9651;-123.1161 49.0084|-1'
    '24.5022 47.6913;-124.4786 47.6977;-124.4581 47.6893;-124.4539 47.6731;-124.4689 47.6572;-124.4935 47.654;-124.'
    '5149 47.6624;-124.5178 47.6776;-124.5022 47.6913'
)
WA_OUTLINE = [[tuple(float(x) for x in pt.split(' ')) for pt in ring.split(';')] for ring in ''.join(WA_OUTLINE_TEXT).split('|')]


def state_of(v):
    """A State as written: None when blank; ('wa', None); ('out', the place's name) for one of PLACES; ('unknown',
    as written) for any other value ("Wash.", "B.C.": listed to fix, the row placed by its County or point)."""
    k = re.sub(r'\s+', ' ', text(v)).lower()
    if not k:
        return None
    if k in WA_STATE:
        return ('wa', None)
    if k in PLACE_NAMES:
        return ('out', PLACE_NAMES[k])
    return ('unknown', text(v))


def in_washington(lat, lon):
    """Whether a point falls inside WA_OUTLINE (an even-odd count over its rings)."""
    inside = False
    for ring in WA_OUTLINE:
        j = len(ring) - 1
        for i in range(len(ring)):
            (xi, yi), (xj, yj) = ring[i], ring[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
    return inside


# How much wider than the counties WA_OUTLINE is (the dashboard's NEAR_KM).
NEAR_EDGE_KM = 2.0


def outline_edge_km(lat, lon):
    """The distance in km from a point to the nearest edge of WA_OUTLINE (a flat plane at the point's latitude)."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.574
    best = float('inf')
    for ring in WA_OUTLINE:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            ax, ay, bx, by = (x1 - lon) * kx, (y1 - lat) * ky, (x2 - lon) * kx, (y2 - lat) * ky
            dx, dy = bx - ax, by - ay
            n = dx * dx + dy * dy
            t = max(0.0, min(1.0, -(ax * dx + ay * dy) / n)) if n else 0.0
            best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def place_of(c):
    """Sets c.washington and c.place (outside: the State's name, else the County as written, else "Outside
    Washington"), in the dashboard's order: the State when known; else the County (one of Washington's, or another
    name: outside); else the point (inside WA_OUTLINE); else Washington's. Sets c.county_check to the County as
    written when it is not Washington's but the point is inside WA_OUTLINE (a misspelling, such as "Snohomosh":
    counted outside, listed to check)."""
    s = state_of(c.values.get('state'))
    written = re.sub(r'\s+', ' ', text(c.values.get('county')))
    if s and s[0] != 'unknown':
        c.washington, c.place = s[0] == 'wa', s[1]
        # A State outside Washington whose point is well inside it ("WY" typed for "WA"?): still
        # outside, listed to check. At least NEAR_EDGE_KM inside the outline, which is that much wider than the
        # counties, so about inside a county, as the dashboard's check; a real farm just over the line is never listed.
        if s[0] == 'out' and c.lat is not None and in_washington(c.lat, c.lon) and outline_edge_km(c.lat, c.lon) >= NEAR_EDGE_KM:
            c.state_check = text(c.values.get('state'))
    elif written:
        c.washington = c.county in WA_COUNTIES
        c.place = None if c.washington else written
        if not c.washington and c.lat is not None and in_washington(c.lat, c.lon):
            c.county_check = written
    elif c.lat is not None:
        c.washington = in_washington(c.lat, c.lon)
        c.place = None if c.washington else OUTSIDE_WA
    else:
        c.washington, c.place = True, None
    c.unknown_state = s[1] if s and s[0] == 'unknown' else None


def reaches_washington(c):
    """Whether a case's outer ring (CONTROL_KM) reaches into Washington: its point or one of 90 points around the ring
    inside WA_OUTLINE (2 km wider than the counties, so a ring within about 2 km of the state line counts too)."""
    if c.lat is None:
        return False
    return in_washington(c.lat, c.lon) or any(in_washington(lat, lon) for lon, lat in circle(c.lat, c.lon, CONTROL_KM, 90))
# The Quarantine Status column's words (site/emergency/types.js QUARANTINE_VALUES; any capitals); any other is listed
# to fix, as the dashboard's "quarantine status not read".
QUARANTINE_WORDS = ('under quarantine', 'quarantined', 'in quarantine', 'released', 'lifted')

# The values WSDA's table uses in three columns the public sees as written (Status also decides gray or colored on the
# public map). On a case the public sees, any other value, a blank included, stops a real run; capitals and extra
# spaces are set aside. Status is checked only when the column is named Status (an older "Surveillance Closed" holds
# yes or no). Each with why it must be one of them, for the stop's message.
PUBLIC_VALUES = {
    'status': (('Active', 'Closed'), 'the public map shows a site as closed (gray) only when its Status says Closed, '
               'so a blank or misspelled Status would show a closed site as active (colored)'),
    'flock_type': (('Backyard', 'Commercial'), 'the public dashboard counts backyard and commercial flocks by it and '
                   'shows it as written'),
    'quarantine_status': (('Under quarantine', 'Released'), 'the public table shows it as written'),
}
PUBLIC_VALUE_LABELS = {'status': 'Status', 'flock_type': 'Flock/Herd Type', 'quarantine_status': 'Quarantine Status'}


def plain(v):
    """A value with its capitals and extra spaces set aside, to compare."""
    return ' '.join(text(v).split()).lower()


def standard_value(role, v):
    return plain(v) in [x.lower() for x in PUBLIC_VALUES[role][0]]

# The kinds of animal and their words: a copy of site/emergency/types/hpai.js kinds (change both together; the tests
# check they match). A blank species counts as birds; a species no word names counts as other animals.
KINDS = [
    ('birds', ['flock', 'flocks'], [
        'poultry', 'chicken', 'turkey', 'duck', 'goose', 'geese', 'bird', 'avian', 'layer', 'broiler', 'gamebird',
        'pigeon', 'dove', 'waterfowl', 'fowl', 'peafowl', 'pheasant', 'quail', 'chukar', 'grouse', 'partridge', 'emu',
        'ostrich', 'rhea', 'swan', 'gull', 'hawk', 'eagle', 'owl', 'falcon', 'raptor', 'crow', 'raven', 'magpie',
        'heron', 'egret', 'pelican', 'cormorant', 'songbird', 'parrot', 'finch', 'sparrow', 'hen', 'chick', 'rooster',
        'pullet', 'bantam', 'peacock', 'peahen', 'guineafowl', 'mallard', 'muscovy', 'squab', 'ratite', 'bobwhite',
        'flock', 'seagull', 'blackbird', 'waterbird', 'goshawk', 'cowbird', 'catbird', 'gosling', 'duckling', 'poult']),
    ('cattle', ['dairy herd', 'dairy herds'], [
        'cattle', 'dairy', 'bovine', 'cow', 'heifer', 'steer', 'calf', 'calves', 'beef', 'holstein', 'angus', 'hereford']),
    ('other', ['premises with other animals', 'premises with other animals'], [
        'goat', 'caprine', 'sheep', 'ovine', 'swine', 'hog', 'porcine', 'pig', 'alpaca', 'llama', 'camelid', 'horse',
        'equine', 'mink', 'cat', 'feline', 'dog', 'canine', 'seal', 'sea lion', 'fox', 'raccoon', 'skunk', 'bear',
        'ferret', 'rabbit', 'deer', 'elk', 'wolf', 'dolphin', 'porpoise']),
]

# Weak words, by kind: some of its words that name it only when no other word names a kind ("Backyard flock" is
# birds, "Sheep flock" other animals only); hpai.js's "weak" (change both together).
WEAK_WORDS = {'birds': ('flock',)}

# The Animal field's words for the kinds, in KINDS' order; a case of two kinds is both, joined: "Birds, Cattle".
ANIMAL_NAMES = ('Birds', 'Cattle', 'Other animals')

# ---- WHICH ANIMALS THE PUBLIC SEES (birds only) --------------------------------------------------------------------
# The kinds (KINDS' first words) whose zones go on the public map and whose rows go in the public cases table. Every
# case's zones are written all the same, for staff. To show cattle too: ('birds', 'cattle'), then copy the tool to the
# work PC again and run it (README.txt, "Showing other animals").
PUBLIC_ANIMALS = ('birds',)

# Written in Species when it is not known yet: counted as blank (birds) and listed with the blanks. Compared as a
# whole with everything but letters and digits taken out, so "N/A", "T.B.D.", "Unknown?", "Not known", "-" and "?"
# are all blank, "Unknown cattle" is not (rules.js BLANK_SPECIES keeps a copy).
BLANK_SPECIES = ('unknown', 'na', 'tbd', 'unknownspecies', 'speciesunknown', 'notknown', 'unk')

# Words a Species may hold besides animal words, not listed to check: any other word, such as a
# farm's name or a place ("Swanson Farms", "Crowley Ranch"), is listed, as it goes public as written.
SPECIES_FILLERS = ('multiple', 'mixed', 'species', 'backyard', 'commercial', 'domestic', 'wild', 'and', 'or', 'other',
                   'with', 'of', 'the', 'a', 'meat', 'egg', 'eggs', 'table', 'breeder', 'breeders', 'upland', 'game',
                   'pet', 'pets', 'hobby', 'exotic', 'captive', 'racing', 'laying', 'adult', 'adults', 'juvenile',
                   'young', 'baby', 'babies', 'market', 'live', 'show', 'unknown', 'herd', 'herds', 'flocks',
                   'premises', 'animal', 'animals', 'guinea', 'pea', 'water')

# At most this many lines named for one kind of problem; then "and N more".
LIST_LIMIT = 10

# What to tell staff when a date or the file itself cannot be read.
DATE_HELP = 'Write dates as M/D/YYYY (3/10/2022) or YYYY-MM-DD (2022-03-10).'
SAVE_HELP = 'In Excel: File > Save As > "CSV UTF-8 (Comma delimited) (*.csv)", then pick that file.'
# A coordinate written with fewer decimals than this may have been rounded by Excel (4 decimals is about 10 meters).
MIN_DECIMALS = 4
# Points that are typing slips, not places: no zones, listed to fix (not the same as no coordinates).
SIGN_SLIP = 'a minus sign missing or extra (122.3 for -122.3?)'
ZERO_POINT = 'a coordinate of 0 (a blank filled with zero?)'
# Species, Status and Flock/Herd Type go public as written: a longer one may hold a name or an address.
LONG_TEXT = 40
# The largest whole number each kind of ArcGIS number field holds.
FIELD_MAX = {'SmallInteger': 32767, 'Integer': 2147483647}


class TableError(Exception):
    """A problem that stops the tool before anything changes."""


# ---- Reading -----------------------------------------------------------------------------------------------------

def text(v):
    return '' if v is None else str(v).strip()


def date_of(v):
    """A date written YYYY-MM-DD, YYYY/M/D or M/D/YYYY (a time after it is ignored), as a date; None otherwise
    (rules.js dateOf)."""
    s = text(v)
    m = re.match(r'^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[ T].*)?$', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})(?:[ T].*)?$', s)
        if not m:
            return None
        y, mo, d = int(m.group(3)), int(m.group(1)), int(m.group(2))
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def number_of(v):
    """A plain number ("47.25", "-122.1", "1e2"); None otherwise (proximity.js number, without its hex and infinity
    forms, which no coordinate uses)."""
    s = text(v)
    if re.match(r'^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$', s):
        return float(s)
    return None


def inventory_of(v):
    """A whole number of animals, with or without thousands commas; None when blank or unreadable, never zero."""
    s = text(v)
    if re.match(r'^\d+$', s) or re.match(r'^\d{1,3}(,\d{3})+$', s):
        return int(s.replace(',', ''))
    return None


def county_of(v):
    """One of Washington's 39 county names in any capitals, with or without "County"; any other name kept as
    written; None when blank."""
    s = re.sub(r'\s+', ' ', text(v))
    if not s:
        return None
    bare = re.sub(r'\s+county$', '', s, flags=re.I).lower()
    for name in WA_COUNTIES:
        if name.lower() == bare:
            return name
    return s


def has_word(species_lower, word):
    """Where the word starts a word of the text (types.js wordStarts)."""
    out = []
    at = species_lower.find(word)
    while at >= 0:
        if at == 0 or not re.match(r'[a-z0-9]', species_lower[at - 1]):
            out.append(at)
        at = species_lower.find(word, at + 1)
    return out


def species_blank(species):
    """Whether a Species is blank, or a placeholder for one (BLANK_SPECIES)."""
    s = re.sub(r'[^a-z0-9]', '', text(species).lower())
    return s == '' or s in BLANK_SPECIES


def kinds_of(species):
    """The kinds of animal a species names, as indices into KINDS (rules.js kindOf): a blank species (or a
    placeholder) is birds, one no word names is other animals."""
    if species_blank(species):
        return [0]
    return kinds_named(species) or [len(KINDS) - 1]


def kinds_named(species):
    """The kinds a species' words name, as indices into KINDS; [] when no word does. A longer word of another kind
    at the same place wins ("pigeon" is a bird, not a pig). A weak word (WEAK_WORDS) counts only when no other word
    names a kind ("Sheep flock" is other animals)."""
    s = re.sub(r'\s+', ' ', text(species).lower())

    def covered(i, w, at):
        return any(j != i and any(len(f) > len(w) and s.startswith(f, at) for f in KINDS[j][2]) for j in range(len(KINDS)))

    def named(weak):
        return [i for i in range(len(KINDS))
                if any((w in WEAK_WORDS.get(KINDS[i][0], ())) == weak and any(not covered(i, w, at) for at in has_word(s, w))
                       for w in KINDS[i][2])]

    return named(False) or named(True)


def plurals(w):
    """An animal word and its plurals: +s, +es, a y as -ies, an f as -ves ("hens", "foxes", "calves")."""
    out = {w, w + 's', w + 'es'}
    if w.endswith('y'):
        out.add(w[:-1] + 'ies')
    if w.endswith('f'):
        out.add(w[:-1] + 'ves')
    return out


ANIMAL_FORMS = None


def odd_species_words(species):
    """The words of a Species that are neither exactly an animal word or its plural (plurals: "Chickens", "Hens",
    "Calves") nor a filler (SPECIES_FILLERS): [] when none. A word that only
    starts with one is listed: "Swanson", "Henry's" (hen), "Dover" (dove). A word with 's is one word ("henry's")."""
    global ANIMAL_FORMS
    if ANIMAL_FORMS is None:
        ANIMAL_FORMS = set(f for _, _, ws in KINDS for w in ws for f in plurals(w)) | plurals('sealion')
    s = re.sub(r'\s+', ' ', text(species).lower()).replace('sea lion', 'sealion').replace('\u2019', "'")
    return [t for t in re.findall(r"[a-z0-9]+(?:'s)?", s) if t not in SPECIES_FILLERS and t not in ANIMAL_FORMS]


def other_animal_type(c):
    """The Flock/Herd Type or Production Type, as typed, when it names an animal other than birds and no bird
    ("Commercial Dairy"), or None."""
    for role in ('flock_type', 'production_type'):
        k = kinds_named(c.values.get(role))
        if k and 0 not in k:
            return c.values.get(role)
    return None


def animal_of(c):
    """The case's Animal field: its kinds' words, joined ("Birds", "Birds, Cattle")."""
    return ', '.join(ANIMAL_NAMES[k] for k in sorted(c.kinds))


def is_public_kind(k):
    return isinstance(PUBLIC_ANIMALS, (tuple, list)) and KINDS[k][0] in PUBLIC_ANIMALS


def is_public(c):
    """Whether the public sees the case: one of its kinds is in PUBLIC_ANIMALS ("Cattle, Chicken" is, as birds)."""
    return any(is_public_kind(k) for k in c.kinds)


def public_words():
    """The animals the public sees, for the check: "birds", "birds and cattle"."""
    return ' and '.join(ANIMAL_NAMES[k].lower() for k in range(len(KINDS)) if is_public_kind(k))


def all_public():
    return all(is_public_kind(k) for k in range(len(KINDS)))


def public_setting_problem():
    """Why PUBLIC_ANIMALS cannot be used, or None: it must be a list of KINDS' first words, at least one. A typing slip
    ('bird', 'Birds') or an empty list would leave the public map empty."""
    keys = [k for k, _, _ in KINDS]
    if not isinstance(PUBLIC_ANIMALS, (tuple, list)) or not PUBLIC_ANIMALS or any(a not in keys for a in PUBLIC_ANIMALS):
        return ('The tool\'s setting PUBLIC_ANIMALS in zone_rules.py is ' + repr(PUBLIC_ANIMALS) + ': it must list one or '
                'more of ' + ', '.join(repr(k) for k in keys) + ', as (\'birds\',). Ask whoever looks after the tool.')
    return None


def round5(x):
    """To 5 decimals as JavaScript's toFixed(5) writes it (an exact half away from zero), so "the same map point"
    is the dashboard's (report.js)."""
    return str(Decimal(x).quantize(Decimal('0.00001'), rounding=ROUND_HALF_UP))


def decode(raw):
    """The file's text: UTF-16 by its byte order mark (Excel's "Unicode Text"), UTF-8 (with or without Excel's byte
    order mark), else Windows' own encoding; TableError when none of them reads it."""
    try:
        if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
            return raw.decode('utf-16')
        try:
            return raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            return raw.decode('cp1252')
    except UnicodeDecodeError:
        raise TableError('The HPAI table could not be read (its characters are in an encoding the tool does not '
                         'know). ' + SAVE_HELP)


def decimals(s):
    """How many digits a written number has after its decimal point (0 for "47" or "4.7e1")."""
    m = re.match(r'^[+-]?\d*\.(\d+)$', s)
    return len(m.group(1)) if m else 0


def sign_slip(lat, lon):
    """Whether the point falls in Washington once a minus sign is put in or taken out (122.3 for -122.3)."""
    b = WA_BOX
    return any(b['south'] <= y <= b['north'] and b['west'] <= x <= b['east']
               for y, x in ((lat, -lon), (-lat, lon), (-lat, -lon)))


class Case(object):
    """One row of the table, as the tool reads it. Never holds Premises, Address or City."""

    def __init__(self, line):
        self.line = line           # the row's number in Excel (the header is row 1)
        self.values = {}       # role -> the cell as written, for the roles in COLUMNS only
        self.case_id = None
        self.confirmed = self.reported = self.close_date = self.release = None
        self.detected = None
        self.closed_flag = False
        self.county = None
        self.washington, self.place, self.unknown_state = True, None, None   # set by place_of
        self.county_check = None
        self.state_check = None
        self.lat = self.lon = None
        self.point_problem = None   # why the row has no usable map point, or None
        self.inventory = None
        self.kinds = [0]
        self.other_type = None      # the type that names another animal, for a blank Species

    def name(self):
        return 'row ' + str(self.line) + (' (' + self.case_id + ')' if self.case_id else '')

    def key(self):
        return round5(self.lat) + ',' + round5(self.lon)


class Table(object):
    def __init__(self):
        self.header = []
        self.columns = {}      # role -> the header's name for it
        self.never_read = []   # the header's names the tool never reads (Premises, Address, City, ...)
        self.missing = []      # roles not found
        self.cases = []
        self.bad = {}          # problem kind -> [Case]


def read_table(raw):
    """The agreed HPAI table from the file's bytes. Only the columns in COLUMNS are kept; a column whose name has
    "address", "location", "street" or "premise" in it is never matched. Raises TableError for a table the tool
    cannot use."""
    try:
        # newline='': the reader itself takes CRLF, LF or CR alone (an old Mac's) as a line's end.
        rows = [r for r in csv.reader(io.StringIO(decode(raw), newline=''))]
    except csv.Error as e:
        raise TableError('The HPAI table could not be read as a CSV file (' + str(e) + '). ' + SAVE_HELP)
    if not rows:
        raise TableError('The HPAI table is empty.')
    if len(rows[0]) == 1 and '\t' in rows[0][0]:
        raise TableError('The HPAI table is separated by tabs (Excel\'s "Unicode Text"?), not commas. ' + SAVE_HELP)
    t = Table()
    t.header = [text(h) for h in rows[0]]
    lower = [h.lower() for h in t.header]
    at = {}
    for role, names in COLUMNS.items():
        for n in names:
            if n.lower() in lower and not PRIVATE.search(t.header[lower.index(n.lower())]):
                at[role] = lower.index(n.lower())
                t.columns[role] = t.header[at[role]]
                break
        else:
            t.missing.append(role)
    t.never_read = [h for h in t.header if NEVER_READ.search(h)]
    if 'lat' in t.missing or 'lon' in t.missing:
        raise TableError('The HPAI table has no Latitude or Longitude column. Check that the file picked is the HPAI '
                         'table, and the two headings\' spelling.')
    if 'close_date' in t.missing and 'status' in t.missing:
        raise TableError('The HPAI table has neither a Close Date nor a Status column, so every case would be active. '
                         'Check that the file picked is the HPAI table, and the headings\' spelling.')

    def bad(kind, c):
        t.bad.setdefault(kind, []).append(c)

    for i, r in enumerate(rows[1:]):
        if all(text(v) == '' for v in r):
            continue
        c = Case(i + 2)
        for role, k in at.items():
            c.values[role] = text(r[k]) if k < len(r) else ''
        # A stray quote mark, in any column (read or not), makes the reader take the next rows into one cell: a cell
        # holding line breaks and many commas. Only tested, never kept.
        if any(('\n' in x or '\r' in x) and x.count(',') >= max(3, len(t.header) // 2) for x in r):
            bad('quotes', c)
        for role in ('species', 'status', 'flock_type'):
            if len(c.values.get(role) or '') > LONG_TEXT:
                bad('long_text', c)
                break
        v = c.values.get
        c.case_id = v('case_id') or None
        for role in ('confirmed', 'reported', 'close_date', 'release'):
            d = date_of(v(role))
            setattr(c, role, d)
            if v(role) and d is None:
                bad('date:' + t.columns[role], c)
        c.detected = c.confirmed or (c.reported if not v('confirmed') else None)
        c.closed_flag = text(v('status')).lower() in CLOSED_WORDS
        c.county = county_of(v('county'))
        # As the dashboard reads it (types.js quarantineStatusOf): the ends trimmed, any capitals, nothing else.
        if v('quarantine_status') and text(v('quarantine_status')).lower() not in QUARANTINE_WORDS:
            bad('quarantine_status', c)
        for role in PUBLIC_VALUES:
            if role in at and not (role == 'status' and t.columns['status'].lower() != 'status') \
                    and not standard_value(role, v(role)):
                bad('value:' + role, c)
        c.inventory = inventory_of(v('inventory'))
        if v('inventory') and c.inventory is None:
            bad('inventory', c)
        c.kinds = kinds_of(v('species'))
        # Listed so staff fill them in or check them: a blank Species (or a placeholder) counts as birds, so goes on
        # the public map; one no word names counts as other animals (so a typing slip would take a flock off it); one
        # naming two kinds counts as each (a farm's name, "Sample Eagle Dairy", would put a dairy on it).
        if 'species' in t.columns:
            named_kinds = kinds_named(v('species'))
            if species_blank(v('species')) and other_animal_type(c):
                # A dairy (say) with no Species would go on the public map as birds: a real run stops.
                c.other_type = other_animal_type(c)
                bad('species_blank_other', c)
            elif species_blank(v('species')):
                bad('species_blank', c)
            elif len(named_kinds) > 1:
                bad('species_mixed', c)
            elif not named_kinds:
                bad('species_unknown', c)
            if named_kinds and odd_species_words(v('species')):
                bad('species_words', c)
        # A digit in Species or Flock/Herd Type: an address or a phone number? Both go public as written (a
        # real run stops).
        if any(re.search(r'\d', v(role) or '') for role in ('species', 'flock_type')):
            bad('digits', c)
        lat_t, lon_t = v('lat') or '', v('lon') or ''
        lat, lon = number_of(lat_t), number_of(lon_t)
        box = WA_BOX
        inside = lat is not None and lon is not None and \
            box['south'] <= lat <= box['north'] and box['west'] <= lon <= box['east']
        if lat == 0 or lon == 0:
            c.point_problem = ZERO_POINT
        elif lat is not None and lon is not None and not inside and sign_slip(lat, lon):
            c.point_problem = SIGN_SLIP
        elif lat is not None and lon is not None and abs(lat) <= 90 and abs(lon) <= 180:
            c.lat, c.lon = lat, lon
            c.out_of_box = not inside
            if 'e' not in (lat_t + lon_t).lower() and min(decimals(lat_t), decimals(lon_t)) < MIN_DECIMALS:
                bad('decimals', c)
        elif not lat_t and not lon_t:
            c.point_problem = 'no coordinates'
        elif not lat_t:
            c.point_problem = 'no latitude'
        elif not lon_t:
            c.point_problem = 'no longitude'
        elif lat is not None and lon is not None and WA_BOX['south'] <= lon <= WA_BOX['north'] \
                and WA_BOX['west'] <= lat <= WA_BOX['east']:
            c.point_problem = 'latitude and longitude look swapped'
        else:
            c.point_problem = 'coordinates not readable'
        if c.point_problem and c.point_problem != 'no coordinates':
            bad('point', c)
        # Washington or not. A State not known is listed to fix; a Washington case's County not one of
        # Washington's, or its point outside the box around Washington, is listed to check.
        place_of(c)
        if c.unknown_state:
            bad('state', c)
        if c.county_check:
            bad('county_check', c)
        if c.state_check:
            bad('state_check', c)
        if c.washington and c.county and c.county not in WA_COUNTIES:
            bad('county', c)
        if c.washington and getattr(c, 'out_of_box', False):
            bad('outside', c)
        t.cases.append(c)
    if not t.cases:
        raise TableError('The HPAI table has no rows.')
    return t


# ---- Active or closed --------------------------------------------------------------------------------------------

def is_closed(c, on, today):
    """Closed on the date (rules.js isPast; the update's three rules): its Close Date on or before
    it; else, with Status saying closed, its Quarantine Release on or before it (a release later than today is not
    taken as the day it closed); else closed when Status says so, on any date."""
    if c.close_date:
        return c.close_date <= on
    if c.closed_flag and c.release and not c.release > today:
        return c.release <= on
    return c.closed_flag


# ---- The zones -----------------------------------------------------------------------------------------------------

EARTH_RADIUS_M = 6378137.0


def destination(lat, lon, km, bearing):
    """The point km away along a bearing (degrees from north) on a sphere, as (lon, lat) (proximity.js destination)."""
    d = km * 1000.0 / EARTH_RADIUS_M
    p1, l1, b = math.radians(lat), math.radians(lon), math.radians(bearing)
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(b))
    l2 = l1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return (((math.degrees(l2) + 540) % 360) - 180, math.degrees(p2))


def circle(lat, lon, km, steps=360):
    """A closed ring of points at the distance around the center, clockwise from north (proximity.js circle)."""
    ring = [destination(lat, lon, km, 360.0 * i / steps) for i in range(steps)]
    return ring + [ring[0]]


def zone_rings(c, zone_type):
    """A zone's rings as (lon, lat) lists: the infection zone one 3 km ring; the control zone the 10 km ring with
    the 3 km ring as its hole (counterclockwise, as ArcGIS writes a hole)."""
    inner = circle(c.lat, c.lon, INFECTION_KM)
    if zone_type == ZONE_INFECTION:
        return [inner]
    return [circle(c.lat, c.lon, CONTROL_KM), list(reversed(inner))]


class Result(object):
    pass


def later(a, b):
    """Whether case a is later than case b: by detection date (none is earliest), then by line."""
    return (a.detected or date.min, a.line) > (b.detected or date.min, b.line)


def public_text(v):
    """Additional information as every zone's public pop-up gets it: trimmed, with < and > taken out, so no markup or
    link can be typed into the pop-up."""
    return re.sub(r'[<>]', '', v or '').strip()


def build(table, on, today, statement_other=None):
    """Everything the tool writes and prints, worked out from the table on the date `on` (today unless a past update
    is checked). Nothing here touches ArcGIS."""
    res = Result()
    res.on, res.today = on, today
    res.later = [c for c in table.cases if c.detected and c.detected > on]
    res.after_today = [c for c in table.cases if c.detected and c.detected > today]
    res.release_after_today = [c for c in table.cases if c.release and c.release > today and not c.close_date and c.closed_flag]
    upto = [c for c in table.cases if not (c.detected and c.detected > on)]
    # The figures are Washington's rows only; a case outside gets its zones only when its outer ring reaches into
    # Washington (they are another agency's surveillance areas otherwise).
    rows = [c for c in upto if c.washington]
    res.rows = rows
    res.outside = [c for c in upto if not c.washington]
    res.outside_active = [c for c in res.outside if not is_closed(c, on, today)]
    res.outside_zoned = [c for c in res.outside if reaches_washington(c)]
    zone_rows = rows + res.outside_zoned
    res.undated = [c for c in rows if not c.detected]
    res.active = [c for c in rows if not is_closed(c, on, today)]
    res.closed_day_unknown = [c for c in rows if c.closed_flag and not c.close_date and (not c.release or c.release > today)]
    res.no_point = [c for c in rows if c.lat is None]

    # One public set per map point, among the cases there of an animal the public sees (PUBLIC_ANIMALS): the latest
    # active case's, or with none active the latest closed case's; a point with no such case shows nothing.
    active_ids = set(id(c) for c in res.active + res.outside_active)
    points = {}
    for c in zone_rows:
        if c.lat is not None:
            points.setdefault(c.key(), []).append(c)
    shown = set()
    for cases in points.values():
        public = [c for c in cases if is_public(c)]
        pool = [c for c in public if id(c) in active_ids] or public
        if not pool:
            continue
        best = pool[0]
        for c in pool[1:]:
            if later(c, best):
                best = c
        shown.add(id(best))
    res.points = points
    res.shared = [cases for cases in points.values() if len(cases) > 1]
    res.open_points = [k for k, cases in points.items() if any(id(c) in active_ids for c in cases)]
    res.public_points = len(shown)
    res.public_open_sets = sum(1 for c in zone_rows if id(c) in shown and id(c) in active_ids)
    res.not_public = [c for c in rows if not is_public(c)]

    other = public_text(statement_other) or None
    res.zones = []
    for c in zone_rows:
        if c.lat is None:
            continue
        open_ = id(c) in active_ids
        s1, s2 = STATEMENT_OPEN if open_ else STATEMENT_CLOSED
        if not c.washington:
            # Named only by a State the tool knows (one of PLACES): never a County or a State as typed, which go
            # public otherwise ("Fraser Valley", "Outside Washington" for "B.C.").
            known = state_of(c.values.get('state'))
            s1 = (OUTSIDE_NOTICE.format(place=known[1]) if known and known[0] == 'out' else OUTSIDE_NOTICE_UNNAMED) + s1
        for zone_type in (ZONE_INFECTION, ZONE_CONTROL):
            res.zones.append({'case': c, 'rings': zone_rings(c, zone_type), 'attributes': {
                'Zone_Type': zone_type, 'Closed_Site': 'No' if open_ else 'Yes',
                'Online_Live': 'Yes' if id(c) in shown else 'No', 'Statement1': s1, 'Statement2': s2,
                'StmtOther': other, 'County': c.county, 'Animal': animal_of(c)}})

    # The figures the check prints (report.js figures on the same rows).
    res.counties = sorted(set(c.county for c in rows if c.county in WA_COUNTIES))
    zoned = [c for c in res.active if c.lat is not None]
    res.area_counties = sorted(set(c.county or COUNTY_NOT_GIVEN for c in zoned))
    res.zoned_active = zoned
    res.active_by_kind = [sum(1 for c in res.active if k in c.kinds) for k in range(len(KINDS))]
    res.zoned_by_kind = [sum(1 for c in rows if c.lat is not None and k in c.kinds) for k in range(len(KINDS))]
    res.areas_by_kind = [sum(1 for c in zoned if k in c.kinds) for k in range(len(KINDS))]
    # The same figures for the animals the public sees, as the public dashboard counts them.
    res.public_rows = [c for c in rows if is_public(c)]
    res.public_active = [c for c in res.active if is_public(c)]
    res.public_counties = sorted(set(c.county for c in res.public_rows if c.county in WA_COUNTIES))
    res.mixed = [c for c in rows if len(c.kinds) > 1]
    return res


# The two files each run saves in the folder: the cases table's rows, and the cases outside Washington by the
# same rules, for the records (never uploaded).
PUBLIC_CSV = 'hpai-cases-public.csv'
OUTSIDE_CSV = 'hpai-cases-outside.csv'


def kept_cases(table, today, outside=False):
    """The cases the cases table holds, in its order: Washington's (place_of), of an animal the public sees
    (PUBLIC_ANIMALS), but not those detected after today. With outside, the cases outside Washington by the same
    rules (hpai-cases-outside.csv)."""
    return [c for c in table.cases if c.washington != outside and is_public(c) and not (c.detected and c.detected > today)]


def case_rows(table, today, outside=False):
    """The cases table's rows: every row of the table of an animal the public sees (the update counts rows without a
    point too) but those detected after today (a date typed wrongly; the check lists them to fix), the eleven fields only, dates as dates at midday
    (so no time zone moves them to the day before). A row detected after a past date checked stays: the dashboard
    counts by date."""
    out = []
    for c in kept_cases(table, today, outside):
        v = c.values.get
        row = []
        for label, _, kind in CASE_FIELDS:
            if kind == 'DATE':
                role = {'Confirmed Diagnosis': 'confirmed', 'Date Reported': 'reported', 'Close Date': 'close_date',
                        'Quarantine Release': 'release'}[label]
                d = getattr(c, role)
                row.append(datetime(d.year, d.month, d.day, 12) if d else None)
            elif kind == 'LONG':
                row.append(c.inventory)
            else:
                role = {'Quarantine Status': 'quarantine_status', 'Status': 'status', 'County': 'county', 'State': 'state',
                        'Flock/Herd Type': 'flock_type', 'Species': 'species'}[label]
                row.append(v(role) or None)
        if outside:
            row.append(c.place)   # the State's name, else the County as written, else "Outside Washington"
        out.append(row)
    return out


def safe_cell(v):
    """A cell as a spreadsheet opens it safely: one starting with =, +, -, @, a tab or a carriage return would be read
    as a formula, so it gets a single quote before it; a lone + or - (a blank written as a dash) is left as it is."""
    if v in ('+', '-'):
        return v
    return "'" + v if v[:1] in ('=', '+', '-', '@', '\t', '\r') else v


def cases_csv(table, today, outside=False):
    """hpai-cases-public.csv: the cases table's rows as a file, a copy for the records (dates as M/D/YYYY). With
    outside, hpai-cases-outside.csv: the cases outside Washington, the same columns and
    Place (where the case is); for the records, never uploaded; the header alone when there are none."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\r\n')
    w.writerow([label for label, _, _ in CASE_FIELDS] + (['Place'] if outside else []))
    for row in case_rows(table, today, outside):
        w.writerow(['' if v is None else (str(v.month) + '/' + str(v.day) + '/' + str(v.year)) if isinstance(v, datetime)
                    else safe_cell(str(v)) for v in row])
    return buf.getvalue()


# ---- Checking the layers before anything is written ----------------------------------------------------------------

def check_zone_fields(fields):
    """Problems with the zones layer, from its fields as (name, type, length): [] when the tool may write to it.
    Today's public zones layer is refused by its own fields, so the tool can never change it."""
    names = {n.lower(): (n, t, ln) for n, t, ln in fields}
    if TODAYS_FIELDS & set(names):
        return ['This looks like today\'s public zones layer; the tool writes only to the new HPAI zones layer '
                '(made from the starter file).']
    out = []
    for name, kind, length in ZONE_FIELDS:
        f = names.get(name.lower())
        if not f:
            out.append('The zones layer has no ' + name + ' field.' +
                       (' An older zones layer may lack it: add it to WSDA HPAI Zones (source) as a String '
                        'field of 100 characters (the item page > Data > Fields > Add field). The public view needs '
                        'no change.' if name == 'Animal' else ''))
        elif kind == 'TEXT' and f[1] not in ('String', 'TEXT'):
            out.append('The zones layer\'s ' + name + ' field is not a text field.')
    need = {'Statement1': len(OUTSIDE_NOTICE.format(place=LONGEST_PLACE)) + len(STATEMENT_OPEN[0]), 'Statement2': len(STATEMENT_OPEN[1]),
            'Animal': len(', '.join(ANIMAL_NAMES))}
    for name, n in need.items():
        f = names.get(name.lower())
        if f and f[2] and f[2] < n:
            out.append('The zones layer\'s ' + name + ' field holds ' + str(f[2]) + ' characters; ' +
                       ('the notice is ' + str(n) + '.' if name != 'Animal' else 'it needs ' + str(n) + ' ("' +
                        ', '.join(ANIMAL_NAMES) + '"): make it a String field of 100 characters.'))
    extra = sorted(n for k, (n, _, _) in names.items() if k not in SYSTEM_FIELDS and k not in [z[0].lower() for z in ZONE_FIELDS])
    if extra:
        out.append('The zones layer has fields the new zones layer does not: ' + ', '.join(extra) + '.')
    return out


def norm(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())


def check_case_fields(fields):
    """Problems with the cases table, from its fields as (name, type, length), and the field each of the eleven is
    written to: (problems, [field name per CASE_FIELDS])."""
    names = {norm(n): (n, t, ln) for n, t, ln in fields}
    out, target = [], []
    for label, arc_name, kind in CASE_FIELDS:
        f = names.get(norm(arc_name))
        if not f:
            out.append('The cases table has no field for ' + label + ' (looked for ' + arc_name + ').' +
                       (' An older cases table may lack it: add it as a String field (the item page > Data > '
                        'Fields > Add), then tick it in the public view\'s fields (the view\'s item page > '
                        'Visualization or Settings > Define view), so the public sees it.'
                        if arc_name in ('Quarantine_Status', 'State') else ''))
            target.append(None)
            continue
        target.append(f[0])
        if kind == 'DATE' and f[1] != 'Date':
            out.append('The cases table\'s ' + f[0] + ' field is a ' + ('"Date only"' if f[1] == 'DateOnly' else f[1]) +
                       ' field; it must be a "Date" field (date and time; the counting rules read it). Make the cases '
                       'table from the starter file (step 2).')
        if kind == 'LONG' and f[1] not in ('Integer', 'SmallInteger', 'BigInteger', 'Double', 'Single'):
            out.append('The cases table\'s ' + f[0] + ' field is not a number field.')
        if kind == 'TEXT' and f[1] not in ('String', 'TEXT'):
            out.append('The cases table\'s ' + f[0] + ' field is a ' + f[1] + ' field; it must be a String (text) '
                       'field.')
    wanted = set(norm(a) for _, a, _ in CASE_FIELDS)
    extra = sorted(n for k, (n, _, _) in names.items() if k not in wanted and k not in SYSTEM_FIELDS)
    if extra:
        out.append('The cases table has fields beyond the eleven: ' + ', '.join(extra) + '. Make it from the starter '
                   'file (step 2), so nothing else of the table reaches ArcGIS Online; a new cases table needs a new '
                   'public view (step 4) and its item ID in the counting rules (step 7).')
    return out, target


def check_online(path, what):
    """Problems with where a layer's data is: [] when it is an online layer (its address starts http:// or https://). The
    starter file's HPAI_Zones and a copy's zones_before have the right fields too, but written to, the public map
    would not change."""
    if re.match(r'https?://', path or '', re.I):
        return []
    return ['The ' + what + ' picked is a file (' + str(path) + '), not the online layer: pick the one added from '
            'the Portal in step 3 (right-click > Properties > Source starts https://).']


def check_system(code):
    """Problems with the zones layer's coordinate system (its factory code): [] for Web Mercator or WGS 84, the two the
    tool's circles go into without a datum change."""
    if code in (3857, 102100, 4326):
        return []
    return ['The zones layer uses a different map projection (code ' + str(code) + ') from the one the tool draws in '
            '(Web Mercator, code 3857, as the starter file makes it). Publish the zones layer from the starter file '
            '(step 2).']


def value_problems(table, res, zone_fields, case_fields, statement_other=None):
    """Values too long or too large for the field they go to, as lines naming the rows: a write would fail on them
    each time. zone_fields and case_fields: the target's fields as (name, type, length), case_fields in CASE_FIELDS'
    order (None for a cases table not given)."""
    out = []
    zl = dict((n.lower(), ln) for n, t, ln in zone_fields)
    other = public_text(statement_other)
    if other and zl.get('stmtother') and len(other) > zl['stmtother']:
        out.append('Additional information has ' + str(len(other)) + ' characters; the zones layer\'s StmtOther field '
                   'holds ' + str(zl['stmtother']) + '.')
    long_county = [z['case'] for z in res.zones if z['attributes']['County'] and zl.get('county')
                   and len(z['attributes']['County']) > zl['county']]
    if long_county:
        seen = []
        for c in long_county:
            if c not in seen:
                seen.append(c)
        out.append('A County longer than the zones layer\'s County field (' + str(zl['county']) + ' characters): ' +
                   named(seen) + '.')
    if case_fields:
        cases = kept_cases(table, res.today)
        for k, row in enumerate(case_rows(table, res.today)):
            for (label, _, _), f, v in zip(CASE_FIELDS, case_fields, row):
                if f is None or v is None:
                    continue
                name, kind, length = f
                if isinstance(v, str) and length and len(v) > length:
                    out.append(label + ' in ' + cases[k].name() + ' has ' + str(len(v)) + ' characters; the cases '
                               'table\'s ' + name + ' field holds ' + str(length) + '.')
                elif isinstance(v, int) and kind in FIELD_MAX and v > FIELD_MAX[kind]:
                    out.append(label + ' in ' + cases[k].name() + ' is ' + str(v) + ', larger than the cases table\'s ' +
                               name + ' field holds.')
    return out


# ---- The check ---------------------------------------------------------------------------------------------------

def long_date(d):
    return d.strftime('%B ') + str(d.day) + d.strftime(', %Y')


def named(cases, limit=LIST_LIMIT, show=None, blank=False):
    """The cases' names, the first `limit` (None: all, as the check file lists them), then how many more. show: a role
    (or a function of the case) whose value as typed follows each name ('row 2 (K 01) "Chickn"'), when it is not
    blank; with blank=True a blank one says so ('row 3 (K 02) (blank)')."""
    def name(c):
        typed = (show(c) if callable(show) else c.values.get(show)) if show else None
        return c.name() + (' "' + typed + '"' if typed else ' (blank)' if show and blank else '')
    names = [name(c) for c in (cases if limit is None else cases[:limit])]
    more = len(cases) - len(names)
    return ', '.join(names) + (', and ' + str(more) + ' more' if more > 0 else '')


def plural(n, one, many):
    return str(n) + ' ' + (one if n == 1 else many)


def by_kind(counts, one, many):
    """Counts by kind of animal, as the Animal field names them: "Birds 70 cases, Cattle 7 cases" (a case of two
    kinds counts in both)."""
    return ', '.join(ANIMAL_NAMES[k] + ' ' + plural(n, one, many) for k, n in enumerate(counts) if n) or 'none'



def to_fix(table, res):
    """The rows staff should fix in the table, one line each: (what, [Case], the column whose typed value follows
    each name, or None)."""
    out = []
    points = table.bad.get('point', [])
    for why in POINT_PROBLEMS:
        cases = [c for c in points if c.point_problem == why]
        if cases:
            out.append(('Coordinates: ' + why + ', no zones until fixed', cases))
    if table.bad.get('outside'):
        out.append(('Coordinates outside Washington (zones drawn; check them)', table.bad['outside']))
    if table.bad.get('decimals'):
        out.append(('Coordinates with fewer than ' + str(MIN_DECIMALS) + ' decimals (zones drawn, maybe in the wrong '
                    'place: Excel saves what the cell shows; format both columns to 5 decimals before saving)',
                    table.bad['decimals']))
    if table.bad.get('quotes'):
        out.append(('A cell holding several lines (a stray quote mark? the rows after it may be inside it; check this '
                    'row and the next ones in Excel)', table.bad['quotes']))
    if table.bad.get('long_text'):
        out.append(('A Species, Status or Flock/Herd Type over ' + str(LONG_TEXT) + ' characters (public as written: '
                    'check it holds no name or address)', table.bad['long_text']))
    for kind in sorted(k for k in table.bad if k.startswith('date:')):
        out.append(('A date that could not be read in ' + kind[5:] + ' (counted as blank; ' + DATE_HELP + ')' +
                    (' A real run stops until it is fixed.' if kind == close_kind(table) else ''), table.bad[kind]))
    if res.after_today:
        out.append(('Detected after today (left out; check the date)', res.after_today))
    if res.release_after_today:
        out.append(('A Quarantine Release later than today (not taken as the day closed)', res.release_after_today))
    if table.bad.get('county'):
        out.append(('A State of Washington with a County that is not one of Washington\'s 39 (counted as written; a typing slip?)', table.bad['county']))
    if table.bad.get('county_check'):
        out.append(('A County that is not one of Washington\'s 39, with its map point in Washington (counted outside '
                    'Washington; fix the spelling, or write the State)', table.bad['county_check'], 'county'))
    if table.bad.get('state_check'):
        out.append(('A State outside Washington with its map point inside Washington (counted outside Washington; if '
                    'it is a Washington case, write WA)', table.bad['state_check'], 'state'))
    if table.bad.get('state'):
        out.append(('A State the tool does not know (placed by its County or map point meanwhile; write WA, Washington, '
                    'or the state or province)', table.bad['state'], 'state'))
    for role, (values, why) in PUBLIC_VALUES.items():
        cases = [c for c in table.bad.get('value:' + role, []) if is_public(c) and not already_stopped(table, role, c)]
        if cases:
            out.append(('A ' + PUBLIC_VALUE_LABELS[role] + ' that is blank or not ' + ' or '.join(values) + ', on a case '
                        'the public sees (' + why + '. A real run stops until it is fixed.)', cases,
                        role))
    quarantine = [c for c in table.bad.get('quarantine_status', []) if c not in table.bad.get('value:quarantine_status', [])
                  or not is_public(c)]
    if quarantine:
        out.append(('A Quarantine Status that is not "Under quarantine" or "Released" (written as given)', quarantine))
    if table.bad.get('inventory'):
        out.append(('A Flock/Herd Inventory that is not a whole number (left blank)', table.bad['inventory']))
    if table.bad.get('species_unknown'):
        out.append(('A Species the tool does not recognize (counted as other animals' +
                    ('' if is_public_kind(len(KINDS) - 1) else ', so not on the public map') + '; a typing slip? '
                    'README.txt, "Species")', table.bad['species_unknown'], 'species'))
    if table.bad.get('species_mixed'):
        out.append(('A Species naming more than one kind of animal (counted as each; check it names the animals, '
                    'not a farm, as "Sample Eagle Dairy" would)', table.bad['species_mixed'], 'species'))
    if table.bad.get('species_words'):
        out.append(('A Species with a word that is not an animal (a farm\'s name or a place? public as written; '
                    'check it)', table.bad['species_words'], 'species'))
    if table.bad.get('species_blank_other'):
        out.append((SPECIES_BLANK_OTHER, table.bad['species_blank_other'], typed_type))
    if table.bad.get('digits'):
        out.append((DIGITS, table.bad['digits'], typed_species_or_type))
    if table.bad.get('species_blank'):
        out.append(('Species blank, or Unknown, N/A, TBD, - or ? (counted as birds' +
                    (', so on the public map' if is_public_kind(0) else '') + '; if this case is not birds, fill in '
                    'Species)', table.bad['species_blank'], 'species'))
    return [x if len(x) == 3 else x + (None,) for x in out]


# Why a row's coordinates give no map point (besides none at all), in the order the check lists them.
POINT_PROBLEMS = ('latitude and longitude look swapped', SIGN_SLIP, ZERO_POINT, 'coordinates not readable', 'no latitude',
                  'no longitude')


def close_kind(table):
    """The table.bad key for a Close Date that could not be read."""
    return 'date:' + table.columns.get('close_date', 'Close Date')


# A table without a Species column: every case would count as birds, so every case would be on the public map.
NO_SPECIES = ('The HPAI table has no Species column (looked for Species and Species Group): every case would count '
              'as birds, on the public map. Check the heading\'s spelling.')


# What a real run stops for in the rows, with what was typed.
SPECIES_BLANK_OTHER = ('Species blank (or Unknown, N/A, TBD, - or ?) where Flock/Herd Type or Production Type names '
                       'another animal (it would go on the public map as birds; fill in Species. A real run stops until '
                       'it is fixed.)')
DIGITS = ('A Species or Flock/Herd Type with a digit in it (an address or a phone number? public as written; take it '
          'out. A real run stops until it is fixed.)')


def typed_type(c):
    return c.other_type


def typed_species_or_type(c):
    return ' / '.join(x for x in (c.values.get('species'), c.values.get('flock_type')) if x and re.search(r'\d', x))


# A Species column with nothing in it (or only Unknown, N/A, ...): the same, every case would count as birds.
EMPTY_SPECIES = ('The HPAI table\'s Species column is blank (or Unknown, N/A, TBD) in every row: every case would count '
                 'as birds, on the public map. Check that the file picked is the HPAI table, with Species filled in.')


def species_problem(table):
    """Why the table's Species cannot be used to keep other animals off the public map, or None."""
    if 'species' in table.missing:
        return NO_SPECIES
    if table.cases and all(species_blank(c.values.get('species')) for c in table.cases):
        return EMPTY_SPECIES
    return None


def blockers(table):
    """What stops a real run (Check only still runs): a Close Date that could not be read would leave a closed site
    active on the public map; without Species (no column, or one blank in every row) every case would go on it as
    birds; a PUBLIC_ANIMALS the tool cannot use would leave the public map empty; on a case the public sees, a County
    that is not one of Washington's 39 (for a case in Washington) or a State the tool does not know would be
    published as typed, and a Status, Flock/Herd Type or Quarantine Status blank or not one of PUBLIC_VALUES would be
    published as typed (a Status, also drawn active)."""
    out = []
    for problem in (public_setting_problem(), species_problem(table)):
        if problem:
            out.append(problem)
    if table.bad.get('species_blank_other'):
        out.append('Species blank where the type names another animal: ' +
                   named(table.bad['species_blank_other'], show=typed_type) + '. Fill in Species.')
    if table.bad.get('digits'):
        out.append('A digit in Species or Flock/Herd Type: ' + named(table.bad['digits'], show=typed_species_or_type) +
                   '. Take it out.')
    cases = table.bad.get(close_kind(table), [])
    if cases:
        out.append('A Close Date that could not be read: ' + named(cases) + '. ' + DATE_HELP)
    # County and State go to the public table as written, so on a case the public sees only a standard value may be
    # written: a name or a note typed there would be published.
    def public(key):
        return [c for c in table.bad.get(key, []) if is_public(c)]
    counties = public('county') + [c for c in public('county_check') if c not in public('county')]
    if counties:
        out.append('A County that is not one of Washington\'s 39, on a case in Washington: ' +
                   named(counties, show='county') + '. Fix the spelling (or, for a case outside Washington, write its '
                   'State); the public table shows County as written.')
    if public('state'):
        out.append('A State the tool does not know: ' + named(public('state'), show='state') +
                   '. Write WA, Washington, or the state or province.')
    for role, (values, why) in PUBLIC_VALUES.items():
        cases = [c for c in public('value:' + role) if not already_stopped(table, role, c)]
        if cases:
            out.append(value_line(role, cases) + '. Write ' + ' or '.join(values) + ' (any capitals): ' + why + '.')
    return out


def already_stopped(table, role, c):
    """Whether a row's Flock/Herd Type already stops for another reason, so it is named once: a blank Species whose
    type names another animal (fill in Species and the case is not public), or a digit in the type itself."""
    return role == 'flock_type' and (c in table.bad.get('species_blank_other', []) or
                                     bool(re.search(r'\d', c.values.get('flock_type') or '')))


def value_line(role, cases, limit=LIST_LIMIT):
    """'A Status that is blank or not Active or Closed, on a case the public sees: row 3 (C 01) "Closd", row 4 (C 02)
    (blank)'."""
    return ('A ' + PUBLIC_VALUE_LABELS[role] + ' that is blank or not ' + ' or '.join(PUBLIC_VALUES[role][0]) +
            ', on a case the public sees: ' + named(cases, limit, show=role, blank=True))


def point_warnings(table):
    """The tool's window, as soon as the table is picked: the rows whose coordinates or dates need a look, each with
    why; '' when there are none."""
    out = []
    for problem in (public_setting_problem(), species_problem(table)):
        if problem:
            out.append(problem + ' A real run stops until it is fixed.')
    points = table.bad.get('point', [])
    for why in POINT_PROBLEMS:
        cases = [c for c in points if c.point_problem == why]
        if cases:
            out.append('No zones, ' + why + ': ' + named(cases) + '.')
    if table.bad.get('outside'):
        out.append('Zones drawn, outside Washington: ' + named(table.bad['outside']) + '.')
    if table.bad.get('decimals'):
        out.append('Zones drawn, coordinates with fewer than ' + str(MIN_DECIMALS) + ' decimals (Excel may have '
                   'rounded them): ' + named(table.bad['decimals']) + '.')
    if table.bad.get('quotes'):
        out.append('A cell holding several lines (a stray quote mark?): ' + named(table.bad['quotes']) + '.')
    if table.bad.get('long_text'):
        out.append('A long Species, Status or Flock/Herd Type (public as written): ' + named(table.bad['long_text']) + '.')
    if table.bad.get('species_unknown'):
        out.append('A Species the tool does not recognize (counted as other animals, not birds): ' +
                   named(table.bad['species_unknown'], show='species') + '.')
    if table.bad.get('species_mixed'):
        out.append('A Species naming more than one kind (counted as each; a farm\'s name?): ' +
                   named(table.bad['species_mixed'], show='species') + '.')
    if table.bad.get('species_blank_other'):
        out.append('Species blank where the type names another animal (a real run stops until Species is filled '
                   'in): ' + named(table.bad['species_blank_other'], show=typed_type) + '.')
    if table.bad.get('digits'):
        out.append('A digit in Species or Flock/Herd Type (a real run stops until it is taken out): ' +
                   named(table.bad['digits'], show=typed_species_or_type) + '.')
    if table.bad.get('species_words'):
        out.append('A Species with a word that is not an animal (public as written): ' +
                   named(table.bad['species_words'], show='species') + '.')
    if table.bad.get('species_blank'):
        out.append('Species blank or Unknown (counted as birds, on the public map): ' +
                   named(table.bad['species_blank'], show='species') + '.')
    dates = [k for k in sorted(table.bad) if k.startswith('date:')]
    for kind in dates:
        out.append('A date not read in ' + kind[5:] + (' (a real run stops until it is fixed)' if kind == close_kind(table)
                                                       else '') + ': ' + named(table.bad[kind]) + '.')
    if dates:
        out.append(DATE_HELP)
    return ' '.join(out)


def outside_line(res):
    """The cases outside Washington by place: "4 cases outside Washington, not counted (2 active):
    British Columbia 1, Idaho 1, Oregon 2." """
    by = {}
    for c in res.outside:
        by[c.place] = by.get(c.place, 0) + 1
    places = sorted(by.items(), key=lambda kv: (-kv[1], kv[0]))
    return (plural(len(res.outside), 'case', 'cases') + ' outside Washington, not counted (' + str(len(res.outside_active)) +
            ' active): ' + ', '.join(k + ' ' + str(n) for k, n in places) + '.')


def check_lines(table, res, check_only, limit=LIST_LIMIT):
    """The check, as (level, text) lines: level 'info' or 'warning' (ArcGIS Pro shows warnings in yellow). One
    ('steps', None) line marks where the toolbox says steps 4 and 5 (the writing), as they happen. limit: how many
    rows each list names (None: all, for the check file)."""
    out = []
    say = lambda t, level='info': out.append((level, t))
    names = lambda cases, show=None: named(cases, limit, show)
    say('HPAI ZONES TOOL, ' + long_date(res.on) + (' (CHECK ONLY: nothing is written)' if check_only else ''))
    say('=' * 50)
    say('[1/5] Reading the HPAI table')
    say('      ' + plural(len(table.cases), 'row', 'rows') + '. Read: ' + ', '.join(table.columns.values()) + '.')
    if table.never_read:
        say('      Never read: ' + ', '.join(table.never_read) + '.')
    for role in table.missing:
        if role not in ('case_id', 'production_type'):
            say('      Not found: ' + COLUMNS[role][0] + '.' + (' The cases table\'s ' + COLUMNS[role][0] +
                ' is left blank.' if role in ('quarantine_status', 'state') else '') +
                (' Every case would count as birds, on the public map: a real run stops.' if role == 'species' else '') +
                ' If the table has it, check the heading\'s spelling (README.txt, "The table").', 'warning')
    say('[2/5] Active or closed on ' + long_date(res.on) + ' (the Emergency dashboard\'s rules)')
    say('      ' + plural(len(res.rows), 'case', 'cases') + '.' + (' ' + plural(len(res.later), 'row', 'rows') +
        ' detected after ' + long_date(res.on) + ' left out: ' + names(res.later) + '.' if res.later else ''))
    say('      ' + str(len(res.active)) + ' active, ' + str(len(res.rows) - len(res.active)) + ' closed.')
    if res.outside:
        say('      ' + outside_line(res) + ' ' + (plural(len(res.outside_zoned), 'case\'s', 'cases\'') + ' 10 km ring reaches '
            'into Washington: zones written, with a notice that it is outside Washington: ' + names(res.outside_zoned) + '.'
            if res.outside_zoned else 'None of their 10 km rings reaches into Washington: no zones.'))
    if res.undated:
        say('      ' + plural(len(res.undated), 'case', 'cases') + ' without a readable detection date, counted in no '
            'month: ' + names(res.undated) + '.')
    if res.closed_day_unknown:
        say('      ' + plural(len(res.closed_day_unknown), 'case', 'cases') + ' closed by Status alone, the day closed '
            'not known (fine; add a Close Date if it is known): ' + names(res.closed_day_unknown) + '.')
    say('[3/5] The zones (3 km infection zone, 3 to 10 km control ring, around each case\'s map point)')
    zoned = [c for c in res.rows if c.lat is not None] + res.outside_zoned
    say('      ' + plural(len(zoned), 'case', 'cases') + ' with a map point' + (' (' + str(len(res.outside_zoned)) +
        ' outside Washington)' if res.outside_zoned else '') + ': ' + str(len(res.zones)) + ' zones, at ' +
        plural(len(res.points), 'map point', 'map points') + ' (' + str(len(res.open_points)) + ' open).')
    if res.no_point:
        say('      ' + plural(len(res.no_point), 'case has no map point and gets', 'cases have no map point and get') +
            ' no zones: ' +
            names(res.no_point) + '.')
    if res.shared:
        say('      ' + plural(len(res.shared), 'map point has', 'map points have') + ' more than one case: every case\'s '
            'zones written, the public sees at most one set (the latest active case\'s of ' + public_words() + ', '
            'or the latest closed one\'s; none at a point without one):')
        for cases in (res.shared if limit is None else res.shared[:limit]):
            say('        ' + names(cases))
        if limit is not None and len(res.shared) > limit:
            say('        and ' + str(len(res.shared) - limit) + ' more')
    mixed = '; a case naming two kinds counts in both' if res.mixed else ''
    say('      By animal (the Animal field' + mixed + '): ' + by_kind(res.zoned_by_kind, 'case', 'cases') + '.')
    if public_setting_problem():
        say('      ' + public_setting_problem(), 'warning')
    elif not all_public():
        hidden = [sum(1 for c in res.not_public if k in c.kinds) for k in range(len(KINDS))]
        say('      The public sees ' + public_words() + ' only (README.txt, "Birds only"): ' +
            plural(res.public_points, 'map point', 'map points') + ' shown.' +
            (' ' + plural(len(res.not_public), 'case', 'cases') + ' of other kinds (' + by_kind(hidden, 'case', 'cases') +
             '): zones written but not shown, and left out of the cases table: ' + names(res.not_public) + '.'
             if res.not_public else ''))
    say('      The open sites\' notice: ' + str(len(STATEMENT_OPEN[0])) + ' characters, written whole.')
    fixes = to_fix(table, res)
    kinds = [plural(n, KINDS[k][1][0], KINDS[k][1][1]) for k, n in enumerate(res.active_by_kind) if n]
    out.append(('steps', None))   # steps 4 and 5 are said by the toolbox, where they happen
    pub = '' if all_public() or public_setting_problem() else '; the public dashboard\'s, ' + public_words() + ': '
    say('THE CHECK (compare with the update)')
    say('  Cases ............................ ' + str(len(res.rows)) +
        ('   (' + pub[2:] + str(len(res.public_rows)) + ')' if pub else ''))
    say('  Active ........................... ' + str(len(res.active)) +
        ('   (' + ', '.join(kinds) + (pub + str(len(res.public_active)) if pub else '') + ')' if kinds else ''))
    if res.outside:
        say('  Outside Washington ............... ' + str(len(res.outside)) + '   (not counted above; ' +
            str(len(res.outside_active)) + ' active)')
    say('  Counties affected ................ ' + str(len(res.counties)) + '   (Washington\'s' +
        (pub + str(len(res.public_counties)) if pub else '') + ')')
    say('  Active surveillance areas ........ ' + str(len(res.zoned_active)) + ' (active cases with a map point), in ' +
        plural(len(res.area_counties), 'county', 'counties') + (' (' + ', '.join(res.area_counties) + ')' if res.area_counties else ''))
    if res.zoned_active:
        say('                                     by animal: ' + by_kind(res.areas_by_kind, 'area', 'areas') +
            ('; on the public map: ' + plural(res.public_open_sets, 'set of zones', 'sets of zones') if pub else ''))
    if fixes:
        say('TO FIX IN THE TABLE (' + plural(sum(len(c) for _, c, _ in fixes), 'row', 'rows') + ')', 'warning')
        for what, cases, show in fixes:
            say('  ' + what + ': ' + names(cases, show) + '.', 'warning')
    return out
