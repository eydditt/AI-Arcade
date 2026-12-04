# Correct option is first in this private writer-only bank; shuffle before publication.
RAW='''Which planet has the Great Red Spot?|Jupiter|Mars|Saturn|Neptune
What is the capital of Japan?|Tokyo|Kyoto|Osaka|Seoul
Which element has symbol Fe?|Iron|Fluorine|Francium|Copper
Which ocean is largest?|Pacific|Atlantic|Indian|Arctic
What is the square root of 144?|12|14|16|11
Which country is home to Machu Picchu?|Peru|Chile|Mexico|Brazil
What is the largest organ of the human body?|Skin|Liver|Heart|Lung
Which instrument usually has 88 keys?|Piano|Violin|Trumpet|Flute
Which gas is most abundant in Earth's atmosphere?|Nitrogen|Oxygen|Carbon dioxide|Helium
Which animal is the largest living land mammal?|African elephant|Giraffe|Rhinoceros|Hippopotamus
What is the currency of Malaysia?|Ringgit|Baht|Rupiah|Peso
Which language uses the keyword def to define functions?|Python|HTML|SQL|CSS
Which country originated pizza as we commonly know it?|Italy|France|Spain|Greece
How many bits are in a byte?|8|4|16|32
Which planet is known as the Red Planet?|Mars|Venus|Mercury|Uranus
What is the chemical formula of water?|H2O|CO2|O2|NaCl
Which mountain is highest above sea level?|Everest|K2|Kilimanjaro|Fuji
What does CPU stand for?|Central Processing Unit|Computer Power Utility|Core Program User|Central Peripheral Unit
Which country is famous for the Taj Mahal?|India|Pakistan|Nepal|Bangladesh
How many degrees are in a right angle?|90|45|180|360
Which continent contains the Sahara Desert?|Africa|Asia|Australia|Europe
Which sport uses a shuttlecock?|Badminton|Tennis|Squash|Table tennis
What is the main ingredient in hummus?|Chickpeas|Potatoes|Rice|Peanuts
Which organ pumps blood?|Heart|Brain|Liver|Kidney
Which natural satellite orbits Earth?|Moon|Titan|Europa|Phobos
What is the capital of Thailand?|Bangkok|Hanoi|Manila|Jakarta
Which number is prime?|17|21|27|33
Which device measures temperature?|Thermometer|Barometer|Compass|Speedometer
Which part of a plant primarily performs photosynthesis?|Leaves|Roots|Flowers|Seeds
Which country is home to the Great Barrier Reef?|Australia|Indonesia|Japan|Canada
Which protocol is used for secure web browsing?|HTTPS|FTP|SMTP|DNS
What is the freezing point of pure water at standard pressure in Celsius?|0|10|32|100
Which city is home to the Petronas Twin Towers?|Kuala Lumpur|Penang|Johor Bahru|Kuching
Which shape has six sides?|Hexagon|Pentagon|Octagon|Triangle
Which vitamin is produced in skin with sunlight exposure?|Vitamin D|Vitamin C|Vitamin B12|Vitamin K
Which country is associated with flamenco?|Spain|Portugal|Brazil|Italy'''
BANK=[(x[0],x[1:]) for x in (line.split('|') for line in RAW.splitlines())]
