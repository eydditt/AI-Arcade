# Canonical game recipes, not a food safety or medical reference.
# name | cuisine | spicy | ingredients
RAW='''Ratatouille|French|no|eggplant,zucchini,tomato,onion,garlic,olive oil
Quiche Lorraine|French|no|egg,cream,bacon,flour,butter
French Onion Soup|French|no|onion,beef stock,bread,cheese,butter
Croque Monsieur|French|no|bread,ham,cheese,butter,milk
Margherita Pizza|Italian|no|flour,tomato,mozzarella,basil,olive oil
Spaghetti Carbonara|Italian|no|pasta,egg,pecorino,guanciale,black pepper
Lasagna|Italian|no|pasta,beef,tomato,milk,cheese
Mushroom Risotto|Italian|no|rice,mushroom,onion,parmesan,butter
Nasi Lemak|Malaysian|yes|rice,coconut milk,anchovy,peanut,egg,chili,cucumber
Chicken Satay|Malaysian|yes|chicken,peanut,turmeric,chili,cucumber
Char Kway Teow|Malaysian|yes|rice noodles,shrimp,egg,bean sprouts,soy sauce,chili
Hainanese Chicken Rice|Singaporean|no|chicken,rice,ginger,garlic,cucumber
Sushi|Japanese|no|rice,salmon,nori,rice vinegar,cucumber
Chicken Teriyaki|Japanese|no|chicken,soy sauce,sugar,ginger,rice
Ramen|Japanese|no|wheat noodles,pork,egg,soy sauce,scallion
Tempura|Japanese|no|shrimp,flour,egg,oil
Pad Thai|Thai|yes|rice noodles,egg,tofu,peanut,tamarind,shrimp,chili
Green Curry|Thai|yes|chicken,coconut milk,green chili,eggplant,basil
Tom Yum|Thai|yes|shrimp,lemongrass,lime,mushroom,chili
Mango Sticky Rice|Thai|no|rice,mango,coconut milk,sugar
Butter Chicken|Indian|yes|chicken,tomato,butter,cream,garam masala,chili
Chicken Biryani|Indian|yes|rice,chicken,onion,yogurt,garam masala,chili
Chana Masala|Indian|yes|chickpea,tomato,onion,ginger,cumin,chili
Palak Paneer|Indian|no|spinach,paneer,onion,garlic,cream
Beef Tacos|Mexican|yes|beef,corn tortilla,onion,tomato,chili,lime
Guacamole|Mexican|no|avocado,lime,onion,tomato,cilantro
Quesadilla|Mexican|no|flour tortilla,cheese,chicken
Chicken Fajitas|Mexican|yes|chicken,bell pepper,onion,tortilla,chili
Bibimbap|Korean|yes|rice,beef,spinach,carrot,egg,gochujang
Bulgogi|Korean|no|beef,soy sauce,garlic,sugar,sesame oil
Kimchi Fried Rice|Korean|yes|rice,kimchi,egg,scallion,sesame oil
Greek Salad|Greek|no|tomato,cucumber,feta,olive,onion,olive oil
Fish and Chips|British|no|cod,potato,flour,oil
Cheeseburger|American|no|beef,bread,cheese,lettuce,tomato
Paella|Spanish|no|rice,shrimp,chicken,saffron,pea,tomato
Falafel|Middle Eastern|no|chickpea,onion,parsley,cumin,garlic,oil'''
RECIPES={}
for line in RAW.splitlines():
    name,cuisine,spicy,ingredients=line.split('|')
    RECIPES[name.casefold()]={'title':name,'cuisine':cuisine,'spicy':spicy=='yes','ingredients':ingredients.split(',')}
# Short game descriptions, not full cooking instructions.
METHODS=[
'Layer sliced vegetables with tomato and garlic; bake until tender.',
'Prepare a pastry shell, fill with egg, cream and bacon, then bake.',
'Caramelize onions, simmer with stock, top with toasted bread and cheese.',
'Layer ham and cheese on bread; add a creamy topping and toast.',
'Shape pizza dough, add tomato and mozzarella, bake and finish with basil.',
'Cook pasta, render guanciale and toss off the heat with egg and cheese.',
'Layer pasta sheets, cooked meat sauce and creamy cheese sauce; bake.',
'Soften mushrooms and onions, stir stock into rice gradually and finish with cheese.',
'Cook coconut rice; serve with sambal, cooked anchovies, peanuts, egg and cucumber.',
'Marinate and cook chicken skewers thoroughly; serve with peanut sauce and cucumber.',
'Stir-fry noodles with cooked shrimp, egg, sprouts, soy sauce and chili.',
'Poach chicken until safely cooked, cook rice with aromatic stock and serve with cucumber.',
'Season cooked rice, roll with nori, cucumber and safely prepared salmon.',
'Cook chicken thoroughly and glaze with soy, sugar and ginger; serve with rice.',
'Simmer broth, cook noodles and pork thoroughly, and add egg and scallion.',
'Coat shrimp in light batter and fry until fully cooked.',
'Stir-fry noodles with cooked shrimp, egg, tofu and tamarind; finish with peanuts.',
'Simmer green chili paste with coconut milk, chicken and vegetables until cooked.',
'Simmer aromatic broth with lemongrass and chili, add shrimp and lime.',
'Steam sticky rice, dress with sweet coconut milk and serve with sliced mango.',
'Cook chicken thoroughly in spiced tomato sauce and finish with butter and cream.',
'Layer spiced cooked chicken with rice and finish with gentle steam.',
'Simmer chickpeas in a spiced tomato and onion sauce.',
'Blend cooked spinach with aromatics, simmer and add paneer.',
'Cook seasoned beef, warm tortillas and assemble with fresh toppings.',
'Mash avocado with lime, tomato, onion and cilantro; serve fresh.',
'Fill tortillas with cheese and cooked chicken; toast both sides.',
'Sear chicken thoroughly with peppers and onions and serve in tortillas.',
'Arrange cooked rice, seasoned vegetables, cooked beef and egg; add gochujang.',
'Marinate beef with soy, garlic and sugar, then cook thoroughly.',
'Stir-fry kimchi and rice with sesame oil; finish with cooked egg and scallion.',
'Toss sliced vegetables with olives, feta and olive oil; serve fresh.',
'Batter and fry cod until cooked; serve with crisp potato chips.',
'Cook the beef patty thoroughly, melt cheese and assemble on a bun.',
'Simmer saffron rice with vegetables, cooked chicken and shrimp until tender.',
'Blend soaked chickpeas with herbs and spices, shape and fry until cooked.'
]
for recipe,method in zip(RECIPES.values(),METHODS):
    recipe['method']=method
