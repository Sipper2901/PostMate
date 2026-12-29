"""Opgavepakkerne, der er der fra start: flere opgaver, der hører sammen, klar til at give videre.

Hver opgave er (dansk, engelsk, point, XP). Alt kan rettes og slettes, og man kan lave sine egne."""

# ruff: noqa: E501
from __future__ import annotations

type Row = tuple[str, str, int, int]

PACKS: list[tuple[str, str, str, list[Row]]] = [
    ("🧹", "Rengøring fredag", "Friday cleaning", [
        ("Støvsug hele huset", "Vacuum the whole house", 30, 30), ("Vask gulvene", "Mop the floors", 30, 30),
        ("Gør badeværelset rent", "Clean the bathroom", 40, 40), ("Tør støv af", "Dust the shelves", 15, 15),
        ("Tøm alle skraldespande", "Empty all the bins", 10, 10),
    ]),
    ("🌅", "Morgen", "Morning", [
        ("Red sengen", "Make the bed", 5, 5), ("Tøm opvaskemaskinen", "Empty the dishwasher", 10, 10),
        ("Smør madpakken", "Pack the lunch box", 10, 10), ("Børst tænder", "Brush teeth", 5, 5),
    ]),
    ("🌙", "Aften", "Evening", [
        ("Ryd bordet af", "Clear the table", 5, 5), ("Fyld opvaskemaskinen", "Load the dishwasher", 10, 10),
        ("Pak tasken til i morgen", "Pack the bag for tomorrow", 5, 5), ("Læg tøj frem", "Lay out clothes", 5, 5),
    ]),
    ("🧸", "Ryd værelset op", "Tidy the bedroom", [
        ("Læg legetøjet på plads", "Put the toys away", 10, 10), ("Læg tøjet til vask", "Put clothes in the laundry", 5, 5),
        ("Støvsug værelset", "Vacuum the bedroom", 15, 15), ("Skift sengetøj", "Change the bed linen", 15, 15),
    ]),
    ("🧺", "Vaskedag", "Laundry day", [
        ("Sortér vasketøjet", "Sort the laundry", 10, 10), ("Sæt en vask over", "Start a wash", 10, 10),
        ("Hæng tøjet op", "Hang up the washing", 15, 15), ("Læg tøjet sammen", "Fold the clothes", 15, 15),
    ]),
    ("🍳", "Aftensmad", "Dinner", [
        ("Køb ind", "Do the shopping", 20, 20), ("Dæk bord", "Set the table", 5, 5),
        ("Lav aftensmad", "Cook dinner", 30, 30), ("Vask op", "Do the washing-up", 15, 15),
    ]),
    ("🌳", "Have og udenfor", "Garden and outdoors", [
        ("Slå græsset", "Mow the lawn", 40, 40), ("Luk bedene", "Weed the flower beds", 30, 30),
        ("Fej indkørslen", "Sweep the driveway", 15, 15), ("Vand planterne", "Water the plants", 10, 10),
    ]),
    ("🎉", "Før der kommer gæster", "Before guests arrive", [
        ("Ryd stuen op", "Tidy the living room", 15, 15), ("Gør toilettet rent", "Clean the toilet", 20, 20),
        ("Støvsug stuen", "Vacuum the living room", 15, 15), ("Dæk bord til gæsterne", "Set the table for guests", 10, 10),
    ]),
    ("🧳", "Før ferien", "Before the holiday", [
        ("Pak kufferten", "Pack the suitcase", 20, 20), ("Tøm køleskabet", "Clear out the fridge", 15, 15),
        ("Tøm skraldespandene", "Empty the bins", 10, 10), ("Vand planterne", "Water the plants", 10, 10),
    ]),
    ("🐶", "Kæledyr", "Pets", [
        ("Gå tur med hunden", "Walk the dog", 15, 15), ("Giv dyrene mad", "Feed the pets", 5, 5),
        ("Rens bur eller kattebakke", "Clean the cage or litter tray", 20, 20),
    ]),
]  # fmt: skip
