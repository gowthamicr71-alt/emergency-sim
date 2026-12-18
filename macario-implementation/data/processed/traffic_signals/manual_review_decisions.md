# Manual review of ambiguous signal-junction geocodes

Reviewed 47 ambiguous junctions from geocoding_results.json. Nothing was accepted or rejected by this review; these are recommendations for the owner.

Categories:
- signal_node_present: at least one candidate is an OSM traffic_signals node.
- bus_stop_only / mixed_bus_stop_and_road: candidates are bus stops or road segments named after the junction. A bus stop or road segment is not the junction point, so these stay unresolved.
- road_segment_only: candidates are road ways named after the junction. A road segment is not a junction point, so these stay unresolved.

## signal_node_present (1)
Recommend accept the signal-node cluster if all signal nodes lie within about 50 m of each other (owner to confirm).

- Jalahalli Cross: traffic_signals at 13.04004,77.51846 (0.0 m); bus_stop at 13.03979,77.51845 (8.4 m); traffic_signals at 13.03989,77.51836 (0.0 m); bus_stop at 13.03982,77.51831 (9.2 m); traffic_signals at 13.04007,77.51842 (0.0 m)

## bus_stop_only (35)
Recommend leave unresolved.

- Adugodi: bus_stop at 12.9492,77.60621 (18.2 m); bus_stop at 12.94473,77.60731 (15.2 m); bus_stop at 12.94396,77.60735 (15.8 m); bus_stop at 12.94409,77.60743 (14.2 m)
- Anepalya: bus_stop at 12.95239,77.60454 (76.6 m); bus_stop at 12.95229,77.60533 (41.4 m)
- BEML Gate: bus_stop at 12.97104,77.65896 (14.5 m); bus_stop at 12.97161,77.65796 (10.0 m); bus_stop at 12.97168,77.65837 (29.9 m); bus_stop at 12.97133,77.65883 (20.0 m)
- Bhadrappa Layout: bus_stop at 13.04722,77.57587 (7.5 m); bus_stop at 13.04708,77.57355 (15.6 m); bus_stop at 13.0471,77.57346 (13.1 m)
- Byappanahalli: bus_stop at 12.98969,77.65417 (74.8 m); bus_stop at 12.98982,77.65403 (84.8 m)
- Chandrika: bus_stop at 13.01449,77.62702 (15.6 m); bus_stop at 12.98948,77.59288 (21.0 m)
- Coles Park: bus_stop at 12.99324,77.60989 (55.8 m); bus_stop at 12.9952,77.60828 (43.8 m); bus_stop at 12.99585,77.60678 (25.9 m)
- Dairy Circle: bus_stop at 13.09953,77.57687 (18.8 m); bus_stop at 12.93914,77.60204 (11.8 m); bus_stop at 13.0993,77.57699 (18.2 m); bus_stop at 12.93569,77.60127 (8.5 m)
- Devasandra: bus_stop at 13.03657,77.56639 (35.6 m); bus_stop at 13.00619,77.70021 (4.4 m)
- Gurappanapalya: bus_stop at 12.92381,77.60045 (38.4 m); bus_stop at 12.91939,77.60019 (63.4 m); bus_stop at 12.91955,77.59993 (62.0 m)
- HOSMAT: bus_stop at 12.96945,77.61612 (73.9 m); bus_stop at 12.96993,77.61171 (43.2 m)
- Hope Farm: bus_stop at 12.98389,77.75167 (40.8 m); bus_stop at 12.98355,77.75367 (85.9 m)
- Johnson Market: bus_stop at 12.96577,77.60693 (35.0 m); bus_stop at 12.96336,77.60668 (48.0 m)
- Katriguppe: bus_stop at 12.92552,77.54996 (8.3 m); bus_stop at 12.9255,77.54961 (6.7 m)
- Kodigehalli Gate: bus_stop at 13.05767,77.59317 (32.5 m); bus_stop at 13.05714,77.59318 (26.2 m); bus_stop at 13.05699,77.59366 (12.3 m)
- Kogilu Cross: bus_stop at 13.10409,77.60094 (49.0 m); bus_stop at 13.10359,77.6012 (8.6 m); bus_stop at 13.10458,77.60048 (86.6 m)
- Koramangala Water Tank: bus_stop at 12.92687,77.62279 (51.7 m); bus_stop at 12.92756,77.6206 (31.0 m); bus_stop at 12.92782,77.62117 (32.4 m); bus_stop at 12.92913,77.62149 (19.9 m)
- Kuvempu Circle: bus_stop at 13.04465,77.56244 (21.9 m); bus_stop at 12.90984,77.52108 (17.2 m)
- Lalbagh Main Gate: bus_stop at 12.95415,77.58568 (30.6 m); bus_stop at 12.95415,77.58468 (43.3 m); bus_stop at 12.95372,77.58584 (76.5 m)
- Madiwala: bus_stop at 12.92019,77.62059 (45.7 m); bus_stop at 12.92054,77.62076 (58.3 m)
- Marenahalli: bus_stop at 12.9699,77.53206 (7.4 m); bus_stop at 12.91475,77.58588 (44.6 m); bus_stop at 12.9152,77.58573 (47.2 m)
- Mekhri Circle: bus_stop at 13.01358,77.58369 (67.8 m); bus_stop at 13.02038,77.58372 (27.9 m); bus_stop at 13.01442,77.58533 (91.5 m); bus_stop at 13.01455,77.58221 (68.0 m)
- Modi Hospital: bus_stop at 12.99755,77.54609 (30.4 m); bus_stop at 12.9974,77.54588 (46.8 m)
- Nagavara: bus_stop at 13.04082,77.61826 (20.0 m); bus_stop at 13.03794,77.62339 (8.9 m); bus_stop at 13.04215,77.61347 (11.4 m)
- Nanjappa Circle: bus_stop at 12.96068,77.60103 (13.3 m); bus_stop at 13.06853,77.56002 (35.3 m)
- Richmond Circle: bus_stop at 12.96574,77.60423 (37.9 m); bus_stop at 12.96363,77.59636 (68.9 m); bus_stop at 12.96758,77.59958 (36.6 m)
- Sadashivanagar: bus_stop at 13.00598,77.57976 (73.3 m); bus_stop at 13.00492,77.58119 (27.7 m); bus_stop at 13.00863,77.5803 (18.7 m)
- Shankar Mutt: bus_stop at 12.99927,77.54156 (16.9 m); bus_stop at 12.99904,77.54162 (18.8 m)
- Siddapura: bus_stop at 12.94617,77.58817 (20.9 m); bus_stop at 12.95609,77.73087 (11.8 m); bus_stop at 12.95644,77.7324 (48.2 m)
- Sirsi Circle: bus_stop at 12.96017,77.55903 (21.1 m); bus_stop at 12.96049,77.55686 (36.2 m); bus_stop at 12.96124,77.55948 (19.9 m)
- Sony World: bus_stop at 12.9375,77.62661 (17.9 m); bus_stop at 12.93696,77.62668 (19.5 m); bus_stop at 12.93706,77.62698 (15.2 m); bus_stop at 12.93716,77.62708 (12.2 m); bus_stop at 12.93816,77.62805 (20.2 m)
- Town Hall: bus_stop at 12.9636,77.58449 (26.6 m); bus_stop at 12.9639,77.58427 (29.3 m)
- Trinity Circle: bus_stop at 12.97077,77.61973 (87.0 m); bus_stop at 12.97278,77.62058 (41.1 m)
- Veeranna Palya: bus_stop at 13.04215,77.61347 (11.4 m); bus_stop at 12.97491,77.49998 (9.4 m)
- Yelahanka Circle: bus_stop at 13.09918,77.59712 (16.6 m); bus_stop at 13.09976,77.59761 (46.5 m); bus_stop at 13.09477,77.59444 (26.4 m)

## mixed_bus_stop_and_road (2)
Recommend leave unresolved.

- Hudson Circle: primary at 12.96709,77.58818 (37.3 m); bus_stop at 12.96684,77.58812 (19.1 m); bus_stop at 12.96795,77.59118 (23.2 m)
- Srinivagilu: bus_stop at 12.93827,77.63284 (19.7 m); secondary at 12.94013,77.62514 (39.5 m); secondary at 12.94428,77.62081 (13.3 m); secondary at 12.94125,77.62416 (1.4 m); residential at 12.93694,77.63238 (8.9 m)

## road_segment_only (9)
Recommend leave unresolved.

- Bagalgunte: tertiary at 13.05672,77.50449 (6.3 m); tertiary at 13.05662,77.50731 (5.5 m)
- Hains: primary at 12.9926,77.60719 (9.3 m); tertiary at 12.99102,77.60714 (7.4 m)
- Kensington: secondary at 12.98462,77.6224 (34.4 m); residential at 12.98227,77.62384 (39.2 m)
- Marathalli Bridge: tertiary at 12.95637,77.707 (7.7 m); tertiary at 12.95665,77.70707 (34.6 m); tertiary at 12.95683,77.70501 (13.4 m)
- Mysore Road: trunk at 12.90963,77.47972 (54.1 m); trunk at 12.91319,77.48579 (18.7 m); trunk at 12.95429,77.54409 (10.3 m)
- Old Madras: trunk at 13.00692,77.68825 (61.6 m); trunk at 13.00836,77.6941 (23.3 m)
- Platform Road: tertiary at 13.00252,77.67321 (33.2 m); primary at 12.98355,77.57128 (23.7 m); primary at 12.98515,77.57216 (9.0 m)
- Puttanna: primary at 12.95716,77.5697 (9.0 m); primary at 12.95724,77.57028 (72.2 m)
- Subbanna: residential at 12.99312,77.71317 (27.8 m); tertiary at 12.96467,77.53255 (0.7 m)
