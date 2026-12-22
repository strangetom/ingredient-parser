#!/usr/bin/env python3

import argparse
import csv
import datetime
import gzip
from dataclasses import dataclass

# Set of FDC IDs to skip because they have a duplicate entry in a more preferred
# dataset.
SKIP_FDC_IDS = frozenset(
    [
        169751,  # Pasta, cooked, enriched, with added salt - duplicate of 2708357 (Pasta, cooked)  # noqa: E501
        169737,  # Pasta, cooked, enriched, without added salt - duplicate of 2708357 (Pasta, cooked)  # noqa: E501
        172014,  # Pasta, cooked, unenriched, with added salt - duplicate of 2708357 (Pasta, cooked)  # noqa: E501
        168928,  # Pasta, cooked, unenriched, without added salt - duplicate of 2708357 (Pasta, cooked)  # noqa: E501
        169506,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 168681 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168686,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, prime, cooked, broiled - duplicate of 168681 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168683,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 168681 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169507,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 168682 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168687,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, prime, cooked, roasted - duplicate of 168682 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168684,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 168682 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169505,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 168680 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168685,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, prime, raw - duplicate of 168680 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169508,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 168680 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168688,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 169510 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169515,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, prime, cooked, broiled - duplicate of 169510 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168691,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 169510 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168689,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 169511 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169516,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, prime, cooked, roasted - duplicate of 169511 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169513,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 169511 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169512,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169509 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169514,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, prime, raw - duplicate of 169509 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168690,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169509 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168676,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 169499 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169504,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, prime, cooked, broiled - duplicate of 169499 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169501,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 169499 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168677,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 169500 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168679,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, prime, cooked, roasted - duplicate of 169500 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169502,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 169500 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168675,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169498 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169503,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, prime, raw - duplicate of 169498 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168678,  # Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169498 (Beef, rib, whole (ribs 6-12), separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168710,  # Beef, round, top round, steak, separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 169531 (Beef, round, top round steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169535,  # Beef, round, top round, steak, separable lean and fat, trimmed to 1/8" fat, prime, cooked, broiled - duplicate of 169531 (Beef, round, top round steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169533,  # Beef, round, top round, steak, separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 169531 (Beef, round, top round steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168723,  # Beef, tenderloin, roast, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 169544 (Beef, tenderloin, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169549,  # Beef, tenderloin, roast, separable lean and fat, trimmed to 1/8" fat, prime, cooked, roasted - duplicate of 169544 (Beef, tenderloin, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169546,  # Beef, tenderloin, roast, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 169544 (Beef, tenderloin, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168722,  # Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 169543 (Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169548,  # Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, prime, cooked, broiled - duplicate of 169543 (Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168725,  # Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 169543 (Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168919,  # Noodles, egg, cooked, enriched, with added salt - duplicate of 169732 (Noodles, egg, enriched, cooked)  # noqa: E501
        169762,  # Noodles, egg, cooked, unenriched, with added salt - duplicate of 169732 (Noodles, egg, enriched, cooked)  # noqa: E501
        168926,  # Noodles, egg, unenriched, cooked, without added salt - duplicate of 169732 (Noodles, egg, enriched, cooked)  # noqa: E501
        168735,  # Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 169558 (Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        168737,  # Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 169558 (Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        168736,  # Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 168734 (Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169559,  # Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 168734 (Beef, bottom sirloin, tri-tip roast, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174772,  # Beef, bottom sirloin, tri-tip roast, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 174770 (Beef, bottom sirloin, tri-tip roast, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173124,  # Beef, bottom sirloin, tri-tip roast, separable lean only, trimmed to 0" fat, select, raw - duplicate of 174770 (Beef, bottom sirloin, tri-tip roast, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168657,  # Beef, brisket, flat half, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 168656 (Beef, brisket, flat half, boneless separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168658,  # Beef, brisket, flat half, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 168656 (Beef, brisket, flat half, boneless separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168743,  # Beef, brisket, flat half, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 168714 (Beef, brisket, flat half, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169570,  # Beef, brisket, flat half, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 168714 (Beef, brisket, flat half, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169440,  # Beef, brisket, flat half, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 170613 (Beef, brisket, flat half, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        169555,  # Beef, brisket, flat half, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 170613 (Beef, brisket, flat half, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        173130,  # Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 169488 (Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        169432,  # Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, select, cooked, braised - duplicate of 169488 (Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        173128,  # Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 168666 (Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173129,  # Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 168666 (Beef, brisket, flat half, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170601,  # Beef, brisket, flat half, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 170210 (Beef, brisket, flat half, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        169469,  # Beef, brisket, flat half, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 170210 (Beef, brisket, flat half, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171818,  # Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 174047 (Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        174768,  # Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, select, cooked, braised - duplicate of 174047 (Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        174057,  # Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174048 (Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174766,  # Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174048 (Beef, brisket, flat half, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170829,  # Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 171227 (Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170830,  # Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 171227 (Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170832,  # Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 170831 (Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170833,  # Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 170831 (Beef, chuck eye Country-Style ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170797,  # Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 170799 (Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170798,  # Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 170799 (Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170800,  # Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171195 (Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171194,  # Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171195 (Beef, chuck eye Country-Style ribs, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171215,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170820 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        171216,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 170820 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        168661,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 168660 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168662,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 168660 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169496,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 168674 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        169497,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 168674 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        169566,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 169565 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168742,  # Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, select, raw - duplicate of 169565 (Beef, chuck eye roast, boneless, America's Beef Roast, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171229,  # Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 171228 (Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171230,  # Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 171228 (Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        170834,  # Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 171231 (Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170835,  # Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 171231 (Beef, chuck eye steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171196,  # Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 170801 (Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171197,  # Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 170801 (Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        170802,  # Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 170804 (Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170803,  # Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 170804 (Beef, chuck eye steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171205,  # Beef, chuck for stew, separable lean and fat, choice, cooked, braised - duplicate of 171203 (Beef, chuck for stew, separable lean and fat, all grades, cooked, braised)  # noqa: E501
        171204,  # Beef, chuck for stew, separable lean and fat, select, cooked, braised - duplicate of 171203 (Beef, chuck for stew, separable lean and fat, all grades, cooked, braised)  # noqa: E501
        170810,  # Beef, chuck for stew, separable lean and fat, choice, raw - duplicate of 171206 (Beef, chuck for stew, separable lean and fat, all grades, raw)  # noqa: E501
        170809,  # Beef, chuck for stew, separable lean and fat, select, raw - duplicate of 171206 (Beef, chuck for stew, separable lean and fat, all grades, raw)  # noqa: E501
        168669,  # Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 168667 (Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        169492,  # Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, select, cooked, braised - duplicate of 168667 (Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        168668,  # Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169491 (Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168670,  # Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169491 (Beef, chuck, arm pot roast, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171817,  # Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 174050 (Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        174767,  # Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, select, cooked, braised - duplicate of 174050 (Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        174056,  # Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174051 (Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174765,  # Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174051 (Beef, chuck, arm pot roast, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168671,  # Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 169494 (Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        168673,  # Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, select, cooked, braised - duplicate of 169494 (Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        169495,  # Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169493 (Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168672,  # Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169493 (Beef, chuck, blade roast, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174023,  # Beef, chuck, clod roast, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 174027 (Beef, chuck, clod roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        171784,  # Beef, chuck, clod roast, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 174027 (Beef, chuck, clod roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        169553,  # Beef, chuck, clod roast, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 174019 (Beef, chuck, clod roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        168730,  # Beef, chuck, clod roast, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 174019 (Beef, chuck, clod roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170822,  # Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 170821 (Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170823,  # Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 170821 (Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171220,  # Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 170824 (Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171221,  # Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 170824 (Beef, chuck, mock tender steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171201,  # Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 170806 (Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170805,  # Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 170806 (Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170807,  # Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171202 (Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170808,  # Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171202 (Beef, chuck, mock tender steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174020,  # Beef, chuck, mock tender steak, separable lean and fat, trimmed to 0" fat, USDA select, cooked, broiled - duplicate of 171783 (Beef, chuck, mock tender steak, separable lean and fat, trimmed to 0" fat, USDA choice, cooked, broiled)  # noqa: E501
        174025,  # Beef, chuck, mock tender steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled - duplicate of 171783 (Beef, chuck, mock tender steak, separable lean and fat, trimmed to 0" fat, USDA choice, cooked, broiled)  # noqa: E501
        169561,  # Beef, chuck, mock tender steak, separable lean only, trimmed to 0" fat, choice, cooked, broiled - duplicate of 174016 (Beef, chuck, mock tender steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        169562,  # Beef, chuck, mock tender steak, separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 174016 (Beef, chuck, mock tender steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        171223,  # Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 171222 (Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170825,  # Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 171222 (Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170827,  # Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 170826 (Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170828,  # Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 170826 (Beef, chuck, short ribs, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169567,  # Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 169569 (Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        169568,  # Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 169569 (Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170783,  # Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 170796 (Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171193,  # Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 170796 (Beef, chuck, short ribs, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173355,  # Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173366 (Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172136,  # Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 173366 (Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172122,  # Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173365 (Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173356,  # Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173365 (Beef, chuck, shoulder clod, shoulder tender, medallion, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173358,  # Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 172133 (Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172124,  # Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 172133 (Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173357,  # Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 172132 (Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172123,  # Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 172132 (Beef, chuck, shoulder clod, shoulder top and center steaks, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172126,  # Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173368 (Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173360,  # Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 173368 (Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172125,  # Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 172134 (Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173359,  # Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 172134 (Beef, chuck, shoulder clod, top blade, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174021,  # Beef, chuck, top blade, separable lean and fat, trimmed to 0" fat, choice, cooked, broiled - duplicate of 174026 (Beef, chuck, top blade, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        174022,  # Beef, chuck, top blade, separable lean and fat, trimmed to 0" fat, select, cooked, broiled - duplicate of 174026 (Beef, chuck, top blade, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        168738,  # Beef, chuck, top blade, separable lean only, trimmed to 0" fat, choice, cooked, broiled - duplicate of 174017 (Beef, chuck, top blade, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        168739,  # Beef, chuck, top blade, separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 174017 (Beef, chuck, top blade, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        171211,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 170816 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171212,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 170816 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171214,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 171213 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170817,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 171213 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170201,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 170605 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        170203,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 170605 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        170608,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 170205 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168653,  # Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, select, raw - duplicate of 170205 (Beef, chuck, under blade center steak, boneless, Denver Cut, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170814,  # Beef, chuck, under blade pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 170813 (Beef, chuck, under blade pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170815,  # Beef, chuck, under blade pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 170813 (Beef, chuck, under blade pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169446,  # Beef, chuck, under blade pot roast or steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 169445 (Beef, chuck, under blade pot roast or steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170603,  # Beef, chuck, under blade pot roast or steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 169445 (Beef, chuck, under blade pot roast or steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170618,  # Beef, chuck, under blade pot roast, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 171208 (Beef, chuck, under blade pot roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170214,  # Beef, chuck, under blade pot roast, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 171208 (Beef, chuck, under blade pot roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170216,  # Beef, chuck, under blade pot roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 169444 (Beef, chuck, under blade pot roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170217,  # Beef, chuck, under blade pot roast, boneless, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 169444 (Beef, chuck, under blade pot roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171218,  # Beef, chuck, under blade steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 171217 (Beef, chuck, under blade steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171219,  # Beef, chuck, under blade steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 171217 (Beef, chuck, under blade steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170811,  # Beef, chuck, under blade steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 171207 (Beef, chuck, under blade steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170812,  # Beef, chuck, under blade steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 171207 (Beef, chuck, under blade steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170206,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, choice, cooked - duplicate of 170609 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, all grades, cooked)  # noqa: E501
        170207,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, select, cooked - duplicate of 170609 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, all grades, cooked)  # noqa: E501
        174014,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 174757 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171777,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 174757 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169486,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, choice, cooked - duplicate of 169484 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, all grades, cooked)  # noqa: E501
        168663,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, select, cooked - duplicate of 169484 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, all grades, cooked)  # noqa: E501
        169485,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169483 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169487,  # Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169483 (Beef, composite of trimmed retail cuts, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170209,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, choice, cooked - duplicate of 170208 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, all grades, cooked)  # noqa: E501
        170610,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, select, cooked - duplicate of 170208 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, all grades, cooked)  # noqa: E501
        174015,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 174760 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171776,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, select, raw - duplicate of 174760 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174012,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174758 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171779,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174758 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169435,  # Beef, flank, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, broiled - duplicate of 168733 (Beef, flank, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        169554,  # Beef, flank, steak, separable lean and fat, trimmed to 0" fat, select, cooked, broiled - duplicate of 168733 (Beef, flank, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        169433,  # Beef, flank, steak, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 169563 (Beef, flank, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169564,  # Beef, flank, steak, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 169563 (Beef, flank, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168611,  # Beef, flank, steak, separable lean only, trimmed to 0" fat, choice, cooked, broiled - duplicate of 174774 (Beef, flank, steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        174775,  # Beef, flank, steak, separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 174774 (Beef, flank, steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        168609,  # Beef, flank, steak, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 174776 (Beef, flank, steak, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174777,  # Beef, flank, steak, separable lean only, trimmed to 0" fat, select, raw - duplicate of 174776 (Beef, flank, steak, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171753,  # Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 173991 (Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        171754,  # Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 173991 (Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        171748,  # Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173987 (Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171749,  # Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173987 (Beef, loin, tenderloin roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174005,  # Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 174004 (Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        746758,  # Beef, loin, tenderloin roast, separable lean only, boneless, trimmed to 0" fat, select, cooked, roasted - duplicate of 174004 (Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        174000,  # Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171765 (Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174001,  # Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171765 (Beef, loin, tenderloin roast, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170238,  # Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 170237 (Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        170640,  # Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 170237 (Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173989,  # Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173988 (Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173990,  # Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173988 (Beef, loin, tenderloin steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170642,  # Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 170641 (Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        170643,  # Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 170641 (Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171768,  # Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171767 (Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171769,  # Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171767 (Beef, loin, tenderloin steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170240,  # Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 170239 (Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168631,  # Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 170239 (Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171751,  # Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 171750 (Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171752,  # Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 171750 (Beef, loin, top loin steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169455,  # Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 168632 (Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        169456,  # Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 168632 (Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        174003,  # Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 174002 (Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171766,  # Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, select, raw - duplicate of 174002 (Beef, loin, top loin steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174712,  # Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 174714 (Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        174713,  # Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 174714 (Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        173072,  # Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 171775 (Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171774,  # Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 171775 (Beef, loin, top loin steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173069,  # Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 173071 (Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        173070,  # Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 173071 (Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        746759,  # Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174011 (Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174009,  # Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174011 (Beef, loin, top loin steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174704,  # Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 173061 (Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        174705,  # Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 173061 (Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        174707,  # Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 174706 (Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173062,  # Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 174706 (Beef, loin, top sirloin cap steak, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        172171,  # Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 172170 (Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        172172,  # Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 172170 (Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        172174,  # Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 172173 (Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173409,  # Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 172173 (Beef, loin, top sirloin cap steak, boneless, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174694,  # Beef, loin, top sirloin filet, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 174693 (Beef, loin, top sirloin filet, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173050,  # Beef, loin, top sirloin filet, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 174693 (Beef, loin, top sirloin filet, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173407,  # Beef, loin, top sirloin petite roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 173051 (Beef, loin, top sirloin petite roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173052,  # Beef, loin, top sirloin petite roast, boneless, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 173051 (Beef, loin, top sirloin petite roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173408,  # Beef, loin, top sirloin petite roast/filet, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 173053 (Beef, loin, top sirloin petite roast/filet, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174695,  # Beef, loin, top sirloin petite roast/filet, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 173053 (Beef, loin, top sirloin petite roast/filet, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173396,  # Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173395 (Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172157,  # Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 173395 (Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172159,  # Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 172158 (Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172160,  # Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 172158 (Beef, plate steak, boneless, inside skirt, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173375,  # Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173373 (Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172138,  # Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 173373 (Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172137,  # Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 173374 (Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172139,  # Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, select, raw - duplicate of 173374 (Beef, plate steak, boneless, inside skirt, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173398,  # Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173397 (Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173399,  # Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 173397 (Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172162,  # Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173400 (Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172163,  # Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173400 (Beef, plate steak, boneless, outside skirt, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173377,  # Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 172140 (Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173379,  # Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 172140 (Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173378,  # Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 173376 (Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172141,  # Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, select, raw - duplicate of 173376 (Beef, plate steak, boneless, outside skirt, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173388,  # Beef, rib eye roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 172150 (Beef, rib eye roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        172149,  # Beef, rib eye roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 172150 (Beef, rib eye roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        171210,  # Beef, rib eye roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 170836 (Beef, rib eye roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        170837,  # Beef, rib eye roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 170836 (Beef, rib eye roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        172154,  # Beef, rib eye roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 172153 (Beef, rib eye roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        172155,  # Beef, rib eye roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 172153 (Beef, rib eye roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        170842,  # Beef, rib eye roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 171239 (Beef, rib eye roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        173372,  # Beef, rib eye roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 171239 (Beef, rib eye roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        173385,  # Beef, rib eye steak, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 173387 (Beef, rib eye steak, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        173386,  # Beef, rib eye steak, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 173387 (Beef, rib eye steak, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        171237,  # Beef, rib eye steak, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 171236 (Beef, rib eye steak, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        171238,  # Beef, rib eye steak, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 171236 (Beef, rib eye steak, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        172165,  # Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 172164 (Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173401,  # Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 172164 (Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173403,  # Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173402 (Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173404,  # Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173402 (Beef, rib eye steak, boneless, lip off, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172144,  # Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 172142 (Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173381,  # Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 172142 (Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173380,  # Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 172143 (Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173382,  # Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, select, raw - duplicate of 172143 (Beef, rib eye steak, boneless, lip off, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173390,  # Beef, rib eye steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 173392 (Beef, rib eye steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        173391,  # Beef, rib eye steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 173392 (Beef, rib eye steak, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        171232,  # Beef, rib eye steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 171209 (Beef, rib eye steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        171233,  # Beef, rib eye steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 171209 (Beef, rib eye steak, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        172152,  # Beef, rib eye steak/roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 172151 (Beef, rib eye steak/roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173389,  # Beef, rib eye steak/roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 172151 (Beef, rib eye steak/roast, bone-in, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171235,  # Beef, rib eye steak/roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 171234 (Beef, rib eye steak/roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170838,  # Beef, rib eye steak/roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 171234 (Beef, rib eye steak/roast, bone-in, lip-on, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173393,  # Beef, rib eye steak/roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 172156 (Beef, rib eye steak/roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173394,  # Beef, rib eye steak/roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 172156 (Beef, rib eye steak/roast, boneless, lip-on, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170840,  # Beef, rib eye steak/roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 170839 (Beef, rib eye steak/roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170841,  # Beef, rib eye steak/roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 170839 (Beef, rib eye steak/roast, boneless, lip-on, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169556,  # Beef, rib eye, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, select, cooked, broiled - duplicate of 169557 (Beef, rib eye, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        169436,  # Beef, rib, eye, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, choice, cooked, broiled - duplicate of 169557 (Beef, rib eye, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        172167,  # Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 172166 (Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        172168,  # Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 172166 (Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        173405,  # Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 172169 (Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173406,  # Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 172169 (Beef, rib, back ribs, bone-in, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172146,  # Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 173383 (Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        172148,  # Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 173383 (Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        172147,  # Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 172145 (Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173384,  # Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, select, raw - duplicate of 172145 (Beef, rib, back ribs, bone-in, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170622,  # Beef, rib, large end (ribs 6-9), separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170621 (Beef, rib, large end (ribs 6-9), separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170218,  # Beef, rib, large end (ribs 6-9), separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 170621 (Beef, rib, large end (ribs 6-9), separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170220,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, choice, cooked, broiled - duplicate of 170219 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        170221,  # Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, select, cooked, broiled - duplicate of 170219 (Beef, rib, small end (ribs 10-12), separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        170624,  # Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 0" fat, choice, cooked, broiled - duplicate of 170623 (Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        170625,  # Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 170623 (Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        174042,  # Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 173123 (Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        174764,  # Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8"fat, choice, cooked, broiled - duplicate of 173123 (Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        174761,  # Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 171810 (Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171802,  # Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 171810 (Beef, rib, small end (ribs 10-12), separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174697,  # Beef, ribeye  petite roast/filet, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 174696 (Beef, ribeye  petite roast/filet, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174698,  # Beef, ribeye  petite roast/filet, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 174696 (Beef, ribeye  petite roast/filet, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173055,  # Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173054 (Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173056,  # Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 173054 (Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        174699,  # Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 173057 (Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174700,  # Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 173057 (Beef, ribeye cap steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        174702,  # Beef, ribeye filet, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 174701 (Beef, ribeye filet, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        174703,  # Beef, ribeye filet, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 174701 (Beef, ribeye filet, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173059,  # Beef, ribeye petite roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 173058 (Beef, ribeye petite roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173060,  # Beef, ribeye petite roast, boneless, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 173058 (Beef, ribeye petite roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170629,  # Beef, round, bottom round, roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted - duplicate of 170227 (Beef, round, bottom round roast, separable lean only, trimmed to 0" fat, select, cooked, roasted)  # noqa: E501
        170631,  # Beef, round, bottom round, roast, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170227 (Beef, round, bottom round roast, separable lean only, trimmed to 0" fat, select, cooked, roasted)  # noqa: E501
        170224,  # Beef, round, bottom round, roast, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170222 (Beef, round, bottom round, roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170627,  # Beef, round, bottom round, roast, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 170222 (Beef, round, bottom round, roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        168699,  # Beef, round, bottom round, roast, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 168696 (Beef, round, bottom round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        169522,  # Beef, round, bottom round, roast, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 168696 (Beef, round, bottom round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        174058,  # Beef, round, bottom round, roast, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174046 (Beef, round, bottom round, roast, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173122,  # Beef, round, bottom round, roast, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174046 (Beef, round, bottom round, roast, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170223,  # Beef, round, bottom round, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 170626 (Beef, round, bottom round, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170225,  # Beef, round, bottom round, steak, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 170626 (Beef, round, bottom round, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        168698,  # Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 169520 (Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        169521,  # Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, select, cooked, braised - duplicate of 169520 (Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        168697,  # Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169519 (Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168700,  # Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169519 (Beef, round, bottom round, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170630,  # Beef, round, bottom round, steak, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 170628 (Beef, round, bottom round, steak, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170226,  # Beef, round, bottom round, steak, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 170628 (Beef, round, bottom round, steak, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        173115,  # Beef, round, bottom round, steak, separable lean only, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 174053 (Beef, round, bottom round, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        174045,  # Beef, round, bottom round, steak, separable lean only, trimmed to 1/8" fat, select, cooked, braised - duplicate of 174053 (Beef, round, bottom round, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        170229,  # Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170228 (Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170632,  # Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 170228 (Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        171746,  # Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 171745 (Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171747,  # Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 171745 (Beef, round, eye of round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170634,  # Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170633 (Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170635,  # Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 170633 (Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173999,  # Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 173998 (Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        746760,  # Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 173998 (Beef, round, eye of round roast, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173984,  # Beef, round, eye of round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw - duplicate of 173985 (Beef, round, eye of round steak, boneless separable lean and fat, trimmed to 0" fat, choice, raw)  # noqa: E501
        173986,  # Beef, round, eye of round steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173985 (Beef, round, eye of round steak, boneless separable lean and fat, trimmed to 0" fat, choice, raw)  # noqa: E501
        173994,  # Beef, round, eye of round steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173993 (Beef, round, eye of round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173995,  # Beef, round, eye of round steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 173993 (Beef, round, eye of round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171773,  # Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 171772 (Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        174008,  # Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 171772 (Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171763,  # Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171762 (Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171764,  # Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171762 (Beef, round, eye of round steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168702,  # Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 169524 (Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168704,  # Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 169524 (Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168701,  # Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169523 (Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168703,  # Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169523 (Beef, round, eye of round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174060,  # Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 171809 (Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        171807,  # Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 171809 (Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        171819,  # Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174049 (Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173120,  # Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174049 (Beef, round, eye of round, roast, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173362,  # Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 173370 (Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172127,  # Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 173370 (Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173361,  # Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173369 (Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173363,  # Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173369 (Beef, round, knuckle, tip center, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173367,  # Beef, round, knuckle, tip side, steak, separable lean and fat, trimmed to 0" fat, all grades, raw - duplicate of 172120 (Beef, round, knuckle, tip side, steak, separable lean and fat , trimmed to 0" fat, select, raw)  # noqa: E501
        173354,  # Beef, round, knuckle, tip side, steak, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 172120 (Beef, round, knuckle, tip side, steak, separable lean and fat , trimmed to 0" fat, select, raw)  # noqa: E501
        172119,  # Beef, round, knuckle, tip side, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 172131 (Beef, round, knuckle, tip side, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172121,  # Beef, round, knuckle, tip side, steak, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 172131 (Beef, round, knuckle, tip side, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172129,  # Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 172135 (Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173364,  # Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 172135 (Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        172128,  # Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173371 (Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        172130,  # Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173371 (Beef, round, outside round, bottom round, steak, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170231,  # Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170230 (Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170232,  # Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 170230 (Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        168646,  # Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 169470 (Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168647,  # Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 169470 (Beef, round, tip round, roast, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169528,  # Beef, round, tip round, roast, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 169526 (Beef, round, tip round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        168706,  # Beef, round, tip round, roast, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 169526 (Beef, round, tip round, roast, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        170636,  # Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 170233 (Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        170637,  # Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 170233 (Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173126,  # Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 173125 (Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173127,  # Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, select, raw - duplicate of 173125 (Beef, round, tip round, roast, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169527,  # Beef, round, tip round, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169525 (Beef, round, tip round, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168705,  # Beef, round, tip round, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169525 (Beef, round, tip round, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171756,  # Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, roasted - duplicate of 171755 (Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173992,  # Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 171755 (Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173983,  # Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173982 (Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171744,  # Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173982 (Beef, round, top round roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171770,  # Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, roasted - duplicate of 174007 (Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        171771,  # Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 174007 (Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, roasted)  # noqa: E501
        173996,  # Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171760 (Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        746761,  # Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171760 (Beef, round, top round roast, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168740,  # Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 169560 (Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168741,  # Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 169560 (Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        173980,  # Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 171743 (Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        173981,  # Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 171743 (Beef, round, top round steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169471,  # Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 168649 (Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        169472,  # Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 168649 (Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171758,  # Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 171757 (Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171759,  # Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 171757 (Beef, round, top round steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170639,  # Beef, round, top round, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 170638 (Beef, round, top round, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170234,  # Beef, round, top round, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 170638 (Beef, round, top round, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        168709,  # Beef, round, top round, separable lean and fat, trimmed to 1/8" fat, choice, cooked, braised - duplicate of 169530 (Beef, round, top round, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        168713,  # Beef, round, top round, separable lean and fat, trimmed to 1/8" fat, select, cooked, braised - duplicate of 169530 (Beef, round, top round, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, braised)  # noqa: E501
        174061,  # Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 171815 (Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        171808,  # Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 171815 (Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        171820,  # Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 171816 (Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173121,  # Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 171816 (Beef, round, top round, steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169461,  # Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 0" fat, USDA select, cooked, broiled - duplicate of 169460 (Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 0" fat, USDA choice, cooked, broiled)  # noqa: E501
        169459,  # Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled - duplicate of 169460 (Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 0" fat, USDA choice, cooked, broiled)  # noqa: E501
        168716,  # Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 172115 (Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        172117,  # Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 172115 (Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        168715,  # Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 173350 (Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        172116,  # Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 173350 (Beef, short loin, porterhouse steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168618,  # Beef, short loin, porterhouse steak, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 168637 (Beef, short loin, porterhouse steak, separable lean only,  trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        168641,  # Beef, short loin, porterhouse steak, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 168637 (Beef, short loin, porterhouse steak, separable lean only,  trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        168639,  # Beef, short loin, porterhouse steak, separable lean only, trimmed to 0" fat, choice, cooked, broiled - duplicate of 168638 (Beef, short loin, porterhouse steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        169463,  # Beef, short loin, porterhouse steak, separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 168638 (Beef, short loin, porterhouse steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        169443,  # Beef, short loin, porterhouse steak, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 169462 (Beef, short loin, porterhouse steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        746762,  # Beef, short loin, porterhouse steak, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 169462 (Beef, short loin, porterhouse steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        746763,  # Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 168643 (Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        169467,  # Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 168643 (Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        168619,  # Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 168642 (Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168645,  # Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 168642 (Beef, short loin, t-bone steak, bone-in, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169466,  # Beef, short loin, t-bone steak, separable lean and fat, trimmed to 0" fat, USDA select, cooked, broiled - duplicate of 169465 (Beef, short loin, t-bone steak, separable lean and fat, trimmed to 0" fat, USDA choice, cooked, broiled)  # noqa: E501
        169464,  # Beef, short loin, t-bone steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled - duplicate of 169465 (Beef, short loin, t-bone steak, separable lean and fat, trimmed to 0" fat, USDA choice, cooked, broiled)  # noqa: E501
        169537,  # Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 173351 (Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        173353,  # Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 173351 (Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        168717,  # Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 172118 (Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173352,  # Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 172118 (Beef, short loin, t-bone steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173116,  # Beef, short loin, top loin, steak, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 171814 (Beef, short loin, top loin steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174041,  # Beef, short loin, top loin, steak, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 171814 (Beef, short loin, top loin steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        170818,  # Beef, shoulder pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 173349 (Beef, shoulder pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        170819,  # Beef, shoulder pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 173349 (Beef, shoulder pot roast or steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169481,  # Beef, shoulder pot roast or steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 169480 (Beef, shoulder pot roast or steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169482,  # Beef, shoulder pot roast or steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 169480 (Beef, shoulder pot roast or steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        171225,  # Beef, shoulder pot roast, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, braised - duplicate of 171224 (Beef, shoulder pot roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171226,  # Beef, shoulder pot roast, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 171224 (Beef, shoulder pot roast, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171198,  # Beef, shoulder pot roast, boneless, separable lean only, trimmed to 0" fat, choice, cooked, braised - duplicate of 171200 (Beef, shoulder pot roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171199,  # Beef, shoulder pot roast, boneless, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 171200 (Beef, shoulder pot roast, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        171785,  # Beef, shoulder steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 171789 (Beef, shoulder steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        171786,  # Beef, shoulder steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 171789 (Beef, shoulder steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168731,  # Beef, shoulder steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 171781 (Beef, shoulder steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168732,  # Beef, shoulder steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 171781 (Beef, shoulder steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168659,  # Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, choice, cooked, grilled - duplicate of 169479 (Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168692,  # Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, select, cooked, grilled - duplicate of 169479 (Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        168707,  # Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, choice, raw - duplicate of 168693 (Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169536,  # Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, select, raw - duplicate of 168693 (Beef, shoulder top blade steak, boneless, separable lean and fat, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169475,  # Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, choice, cooked, grilled - duplicate of 168654 (Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        169476,  # Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, select, cooked, grilled - duplicate of 168654 (Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, all grades, cooked, grilled)  # noqa: E501
        169478,  # Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, choice, raw - duplicate of 169477 (Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        168655,  # Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, select, raw - duplicate of 169477 (Beef, shoulder top blade steak, boneless, separable lean only, trimmed to 0" fat, all grades, raw)  # noqa: E501
        169545,  # Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 169542 (Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168724,  # Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169542 (Beef, tenderloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173117,  # Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 171811 (Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        174043,  # Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 171811 (Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        174762,  # Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 171812 (Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171803,  # Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 171812 (Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173064,  # Beef, top loin filet, boneless, separable lean and fat, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 173063 (Beef, top loin filet, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        173065,  # Beef, top loin filet, boneless, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 173063 (Beef, top loin filet, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        174689,  # Beef, top loin filet, boneless, separable lean only, trimmed to 1/8" fat, choice, cooked, grilled - duplicate of 174688 (Beef, top loin filet, boneless, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        174690,  # Beef, top loin filet, boneless, separable lean only, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 174688 (Beef, top loin filet, boneless, separable lean only, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        174709,  # Beef, top loin petite roast, boneless, separable lean and fat, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 174708 (Beef, top loin petite roast, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        174710,  # Beef, top loin petite roast, boneless, separable lean and fat, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 174708 (Beef, top loin petite roast, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        173047,  # Beef, top loin petite roast, boneless, separable lean only, trimmed to 1/8" fat, choice, cooked, roasted - duplicate of 173046 (Beef, top loin petite roast, boneless, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        173048,  # Beef, top loin petite roast, boneless, separable lean only, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 173046 (Beef, top loin petite roast, boneless, separable lean only, trimmed to 1/8" fat, all grades, cooked, roasted)  # noqa: E501
        173066,  # Beef, top loin petite roast/filet, boneless, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 174711 (Beef, top loin petite roast/filet, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173067,  # Beef, top loin petite roast/filet, boneless, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 174711 (Beef, top loin petite roast/filet, boneless, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174691,  # Beef, top loin petite roast/filet, boneless, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 173049 (Beef, top loin petite roast/filet, boneless, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        174692,  # Beef, top loin petite roast/filet, boneless, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 173049 (Beef, top loin petite roast/filet, boneless, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169458,  # Beef, top sirloin, steak, separable lean and fat, trimmed to 0" fat, choice, cooked, broiled - duplicate of 169457 (Beef, top sirloin, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        168633,  # Beef, top sirloin, steak, separable lean and fat, trimmed to 0" fat, select, cooked, broiled - duplicate of 169457 (Beef, top sirloin, steak, separable lean and fat, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        168729,  # Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 168727 (Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        169552,  # Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 168727 (Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168728,  # Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, choice, raw - duplicate of 168726 (Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        169551,  # Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 168726 (Beef, top sirloin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        168635,  # Beef, top sirloin, steak, separable lean only, trimmed to 0" fat, choice, cooked, broiled - duplicate of 168634 (Beef, top sirloin, steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        168636,  # Beef, top sirloin, steak, separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 168634 (Beef, top sirloin, steak, separable lean only, trimmed to 0" fat, all grades, cooked, broiled)  # noqa: E501
        173118,  # Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 174054 (Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        174044,  # Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 174054 (Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        174763,  # Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, choice, raw - duplicate of 174055 (Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        171804,  # Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, select, raw - duplicate of 174055 (Beef, top sirloin, steak, separable lean only, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        172680,  # Bread, raisin, enriched - duplicate of 2707644 (Bread, raisin)
        172817,  # Bread, raisin, unenriched - duplicate of 2707644 (Bread, raisin)
        790508,  # Butter, stick, salted - duplicate of 2710155 (Butter, stick)
        789828,  # Butter, stick, unsalted - duplicate of 2710155 (Butter, stick)
        2705735,  # Cheese, Swiss - duplicate of 746767 (Cheese, swiss)
        169753,  # Rice, white, long-grain, regular, cooked, enriched, with salt - duplicate of 168878 (Rice, white, long-grain, regular, enriched, cooked)  # noqa: E501
        168935,  # Rice, white, long-grain, regular, cooked, unenriched, with salt - duplicate of 168878 (Rice, white, long-grain, regular, enriched, cooked)  # noqa: E501
        171019,  # Salad dressing, italian dressing, commercial, regular - duplicate of 2758987 (Salad dressing, Italian dressing, commercial, regular)  # noqa: E501
        171022,  # Salad dressing, italian dressing, commercial, regular, without salt - duplicate of 2758987 (Salad dressing, Italian dressing, commercial, regular)  # noqa: E501
        170543,  # Taro, cooked, with salt - duplicate of 2709567 (Taro, cooked)
        168486,  # Taro, cooked, without salt - duplicate of 2709567 (Taro, cooked)
        2710181,  # Almond oil - duplicate of 171031 (Oil, almond)
        168492,  # Amaranth leaves, cooked, boiled, drained, with salt - duplicate of 169202 (Amaranth leaves, cooked, boiled, drained, without salt)  # noqa: E501
        167773,  # Applesauce, canned, sweetened, with salt - duplicate of 171696 (Applesauce, canned, sweetened, without salt)  # noqa: E501
        2709221,  # Apricot, raw - duplicate of 171697 (Apricots, raw)
        168493,  # Arrowhead, cooked, boiled, drained, with salt - duplicate of 169204 (Arrowhead, cooked, boiled, drained, without salt)  # noqa: E501
        169311,  # Artichokes, (globe or french), cooked, boiled, drained, with salt - duplicate of 168386 (Artichokes, (globe or french), cooked, boiled, drained, without salt)  # noqa: E501
        169312,  # Artichokes, (globe or french), frozen, cooked, boiled, drained, with salt - duplicate of 168388 (Artichokes, (globe or french), frozen, cooked, boiled, drained, without salt)  # noqa: E501
        169313,  # Asparagus, cooked, boiled, drained, with salt - duplicate of 168390 (Asparagus, cooked, boiled, drained)  # noqa: E501
        168494,  # Asparagus, frozen, cooked, boiled, drained, with salt - duplicate of 169209 (Asparagus, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        2707785,  # Bagel, multigrain - duplicate of 171852 (Bagels, multigrain)
        2707772,  # Bagel, oat bran - duplicate of 172666 (Bagels, oat bran)
        2707732,  # Bagel, wheat - duplicate of 167533 (Bagels, wheat)
        2707708,  # Bagel, whole grain white - duplicate of 174092 (Bagels, whole grain white)  # noqa: E501
        174899,  # Bagels, plain, enriched, with calcium propionate (includes onion, poppy, sesame) - duplicate of 175051 (Bagels, plain, unenriched, without calcium propionate(includes onion, poppy, sesame))  # noqa: E501
        175050,  # Bagels, plain, unenriched, with calcium propionate (includes onion, poppy, sesame) - duplicate of 175051 (Bagels, plain, unenriched, without calcium propionate(includes onion, poppy, sesame))  # noqa: E501
        175049,  # Bagels, plain, enriched, without calcium propionate (includes onion, poppy, sesame) - duplicate of 175051 (Bagels, plain, unenriched, without calcium propionate(includes onion, poppy, sesame))  # noqa: E501
        168495,  # Balsam-pear (bitter gourd), leafy tips, cooked, boiled, drained, with salt - duplicate of 168392 (Balsam-pear (bitter gourd), leafy tips, cooked, boiled, drained, without salt)  # noqa: E501
        168496,  # Balsam-pear (bitter gourd), pods, cooked, boiled, drained, with salt - duplicate of 168394 (Balsam-pear (bitter gourd), pods, cooked, boiled, drained, without salt)  # noqa: E501
        168497,  # Bamboo shoots, cooked, boiled, drained, with salt - duplicate of 169211 (Bamboo shoots, cooked, boiled, drained, without salt)  # noqa: E501
        2709224,  # Banana, raw - duplicate of 173944 (Bananas, raw)
        2709750,  # Barbecue sauce - duplicate of 174523 (Sauce, barbecue)
        173789,  # Beans, adzuki, mature seed, cooked, boiled, with salt - duplicate of 173728 (Beans, adzuki, mature seeds, cooked, boiled, without salt)  # noqa: E501
        175239,  # Beans, black turtle, mature seeds, cooked, boiled, with salt - duplicate of 175187 (Beans, black turtle, mature seeds, cooked, boiled, without salt)  # noqa: E501
        175237,  # Beans, black, mature seeds, cooked, boiled, with salt - duplicate of 173735 (Beans, black, mature seeds, cooked, boiled, without salt)  # noqa: E501
        175240,  # Beans, cranberry (roman), mature seeds, cooked, boiled, with salt - duplicate of 173736 (Beans, cranberry (roman), mature seeds, cooked, boiled, without salt)  # noqa: E501
        175241,  # Beans, french, mature seeds, cooked, boiled, with salt - duplicate of 173739 (Beans, french, mature seeds, cooked, boiled, without salt)  # noqa: E501
        173790,  # Beans, great northern, mature seeds, cooked, boiled, with salt - duplicate of 175191 (Beans, great northern, mature seeds, cooked, boiled, without salt)  # noqa: E501
        173792,  # Beans, kidney, all types, mature seeds, cooked, boiled, with salt - duplicate of 173740 (Beans, kidney, all types, mature seeds, cooked, boiled, without salt)  # noqa: E501
        173793,  # Beans, kidney, california red, mature seeds, cooked, boiled, with salt - duplicate of 173743 (Beans, kidney, california red, mature seeds, cooked, boiled, without salt)  # noqa: E501
        169315,  # Beans, kidney, mature seeds, sprouted, cooked, boiled, drained, with salt - duplicate of 168395 (Beans, kidney, mature seeds, sprouted, cooked, boiled, drained, without salt)  # noqa: E501
        175242,  # Beans, kidney, red, mature seeds, cooked, boiled, with salt - duplicate of 175194 (Beans, kidney, red, mature seeds, cooked, boiled, without salt)  # noqa: E501
        173794,  # Beans, navy, mature seeds, cooked, boiled, with salt - duplicate of 173746 (Beans, navy, mature seeds, cooked, boiled, without salt)  # noqa: E501
        168500,  # Beans, navy, mature seeds, sprouted, cooked, boiled, drained, with salt - duplicate of 169140 (Beans, navy, mature seeds, sprouted, cooked, boiled, drained, without salt)  # noqa: E501
        173795,  # Beans, pink, mature seeds, cooked, boiled, with salt - duplicate of 175198 (Beans, pink, mature seeds, cooked, boiled, without salt)  # noqa: E501
        168501,  # Beans, pinto, immature seeds, frozen, cooked, boiled, drained, with salt - duplicate of 169959 (Beans, pinto, immature seeds, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        173796,  # Beans, pinto, mature seeds, cooked, boiled, with salt - duplicate of 175200 (Beans, pinto, mature seeds, cooked, boiled, without salt)  # noqa: E501
        169319,  # Beans, pinto, mature seeds, sprouted, cooked, boiled, drained, with salt - duplicate of 170087 (Beans, pinto, mature seeds, sprouted, cooked, boiled, drained, without salt)  # noqa: E501
        175246,  # Beans, small white, mature seeds, cooked, boiled, with salt - duplicate of 173750 (Beans, small white, mature seeds, cooked, boiled, without salt)  # noqa: E501
        169321,  # Beans, snap, green, cooked, boiled, drained, with salt - duplicate of 169141 (Beans, snap, green, cooked, boiled, drained, without salt)  # noqa: E501
        169323,  # Beans, snap, yellow, cooked, boiled, drained, with salt - duplicate of 169322 (Beans, snap, yellow, cooked, boiled, drained, without salt)  # noqa: E501
        169327,  # Beans, snap, yellow, frozen, cooked, boiled, drained, with salt - duplicate of 169326 (Beans, snap, yellow, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        175249,  # Beans, white, mature seeds, cooked, boiled, with salt - duplicate of 175203 (Beans, white, mature seeds, cooked, boiled, without salt)  # noqa: E501
        174773,  # Beef, bottom sirloin, tri-tip roast, separable lean only, trimmed to 0" fat, select, cooked, roasted - duplicate of 174771 (Beef, bottom sirloin, tri-tip roast, separable lean only, trimmed to 0" fat, choice, cooked, roasted)  # noqa: E501
        169431,  # Beef, carcass, separable lean and fat, select, raw - duplicate of 169430 (Beef, carcass, separable lean and fat, choice, raw)  # noqa: E501
        170614,  # Beef, chuck, arm pot roast, separable lean and fat, trimmed to 0" fat, select, cooked, braised - duplicate of 170213 (Beef, chuck, arm pot roast, separable lean and fat, trimmed to 0" fat, all grades, cooked, braised)  # noqa: E501
        170616,  # Beef, chuck, arm pot roast, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 170615 (Beef, chuck, arm pot roast, separable lean only, trimmed to 0" fat, choice, cooked, braised)  # noqa: E501
        171778,  # Beef, composite of trimmed retail cuts, separable lean only, trimmed to 1/8" fat, select, cooked - duplicate of 174759 (Beef, composite of trimmed retail cuts, separable lean only, trimmed to 1/8" fat, all grades, cooked)  # noqa: E501
        168720,  # Beef, loin, top loin, separable lean and fat, trimmed to 1/8" fat, select, cooked, grilled - duplicate of 169539 (Beef, loin, top loin, separable lean and fat, trimmed to 1/8" fat, all grades, cooked, grilled)  # noqa: E501
        168719,  # Beef, loin, top loin, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 169540 (Beef, loin, top loin, separable lean and fat, trimmed to 1/8" fat, choice, raw)  # noqa: E501
        169437,  # Beef, rib, eye, small end (ribs 10-12), separable lean only, trimmed to 0" fat, choice, raw - duplicate of 168621 (Beef, rib eye, small end (ribs 10-12), separable lean only, trimmed to 0" fat, select, raw)  # noqa: E501
        168648,  # Beef, rib, eye, small end (ribs 10- 12) separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 169438 (Beef, rib, eye, small end (ribs 10-12), separable lean only, trimmed to 0" fat, choice, cooked, broiled)  # noqa: E501
        170620,  # Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 0" fat, select, cooked, roasted - duplicate of 170619 (Beef, rib, large end (ribs 6-9), separable lean and fat, trimmed to 0" fat, choice, cooked, roasted)  # noqa: E501
        171806,  # Beef, round, bottom round , roast, separable lean only, trimmed to 1/8" fat, select, cooked, roasted - duplicate of 174059 (Beef, round, bottom round, roast, separable lean only, trimmed to 1/8" fat, choice, cooked, roasted)  # noqa: E501
        169518,  # Beef, round, full cut, separable lean and fat, trimmed to 1/8" fat, select, cooked, broiled - duplicate of 168695 (Beef, round, full cut, separable lean and fat, trimmed to 1/8" fat, choice, cooked, broiled)  # noqa: E501
        169517,  # Beef, round, full cut, separable lean and fat, trimmed to 1/8" fat, select, raw - duplicate of 168694 (Beef, round, full cut, separable lean and fat, trimmed to 1/8" fat, choice, raw)  # noqa: E501
        168617,  # Beef, round, full cut, separable lean only, trimmed to 1/4" fat, select, cooked, broiled - duplicate of 168616 (Beef, round, full cut, separable lean only, trimmed to 1/4" fat, choice, cooked, broiled)  # noqa: E501
        170236,  # Beef, round, top round, separable lean only, trimmed to 0" fat, select, cooked, braised - duplicate of 170235 (Beef, round, top round, separable lean only, trimmed to 0" fat, choice, cooked, braised)  # noqa: E501
        169468,  # Beef, short loin, t-bone steak, separable lean only, trimmed to 0" fat, select, cooked, broiled - duplicate of 168644 (Beef, short loin, t-bone steak, separable lean only, trimmed to 0" fat, choice, cooked, broiled)  # noqa: E501
        168721,  # Beef, short loin, top loin, steak, separable lean and fat, trimmed to 1/8" fat, prime, raw - duplicate of 169538 (Beef, short loin, top loin, steak, separable lean and fat, trimmed to 1/8" fat, all grades, raw)  # noqa: E501
        173119,  # Beef, short loin, top loin, steak, separable lean only, trimmed to 1/8" fat, choice, cooked, broiled - duplicate of 171813 (Beef, short loin, top loin, steak, separable lean only, trimmed to 1/8" fat, all grades, cooked, broiled)  # noqa: E501
        168508,  # Beet greens, cooked, boiled, drained, with salt - duplicate of 170376 (Beet greens, cooked, boiled, drained, without salt)  # noqa: E501
        168506,  # Beets, cooked, boiled. drained, with salt - duplicate of 169146 (Beets, cooked, boiled, drained)  # noqa: E501
        168509,  # Borage, cooked, boiled, drained, with salt - duplicate of 170482 (Borage, cooked, boiled, drained, without salt)  # noqa: E501
        2707728,  # Bread, French or Vienna, whole wheat - duplicate of 174091 (Bread, french or vienna, whole wheat)  # noqa: E501
        174915,  # Bread, pita, white, enriched - duplicate of 172816 (Bread, pita, white, unenriched)  # noqa: E501
        2707730,  # Bread, pita, whole wheat - duplicate of 174916 (Bread, pita, whole-wheat)  # noqa: E501
        172681,  # Bread, raisin, enriched, toasted - duplicate of 2707645 (Bread, raisin, toasted)  # noqa: E501
        2707718,  # Bread, sprouted wheat - duplicate of 171850 (Bread, wheat, sprouted)
        2707719,  # Bread, sprouted wheat, toasted - duplicate of 171851 (Bread, wheat, sprouted, toasted)  # noqa: E501
        173798,  # Broadbeans (fava beans), mature seeds, cooked, boiled, with salt - duplicate of 173753 (Broadbeans (fava beans), mature seeds, cooked, boiled, without salt)  # noqa: E501
        169328,  # Broadbeans, immature seeds, cooked, boiled, drained, with salt - duplicate of 170378 (Broadbeans, immature seeds, cooked, boiled, drained, without salt)  # noqa: E501
        2709658,  # Broccoli, Chinese, cooked - duplicate of 169392 (Broccoli, chinese, cooked)  # noqa: E501
        168510,  # Broccoli, cooked, boiled, drained, with salt - duplicate of 169967 (Broccoli, cooked, boiled, drained, without salt)  # noqa: E501
        168511,  # Broccoli, frozen, chopped, cooked, boiled, drained, with salt - duplicate of 169969 (Broccoli, frozen, chopped, cooked, boiled, drained, without salt)  # noqa: E501
        168512,  # Broccoli, frozen, spears, cooked, boiled, drained, with salt - duplicate of 170380 (Broccoli, frozen, spears, cooked, boiled, drained, without salt)  # noqa: E501
        168513,  # Brussels sprouts, cooked, boiled, drained, with salt - duplicate of 169971 (Brussels sprouts, cooked, boiled, drained, without salt)  # noqa: E501
        169332,  # Brussels sprouts, frozen, cooked, boiled, drained, with salt - duplicate of 169973 (Brussels sprouts, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        169333,  # Burdock root, cooked, boiled, drained, with salt - duplicate of 170384 (Burdock root, cooked, boiled, drained, without salt)  # noqa: E501
        169334,  # Butterbur, cooked, boiled, drained, with salt - duplicate of 170386 (Butterbur, cooked, boiled, drained, without salt)  # noqa: E501
        168517,  # Cabbage, chinese (pak-choi), cooked, boiled, drained, with salt - duplicate of 170391 (Cabbage, chinese (pak-choi), cooked, boiled, drained, without salt)  # noqa: E501
        169337,  # Cabbage, chinese (pe-tsai), cooked, boiled, drained, with salt - duplicate of 169980 (Cabbage, chinese (pe-tsai), cooked, boiled, drained, without salt)  # noqa: E501
        168515,  # Cabbage, red, cooked, boiled, drained, with salt - duplicate of 169978 (Cabbage, red, cooked, boiled, drained, without salt)  # noqa: E501
        168516,  # Cabbage, savoy, cooked, boiled, drained, with salt - duplicate of 170389 (Cabbage, savoy, cooked, boiled, drained, without salt)  # noqa: E501
        172700,  # Cake, coffeecake, cinnamon with crumb topping, commercially prepared, enriched - duplicate of 175052 (Cake, coffeecake, cinnamon with crumb topping, commercially prepared, unenriched)  # noqa: E501
        174940,  # Cake, pound, commercially prepared, other than all butter, enriched - duplicate of 175053 (Cake, pound, commercially prepared, other than all butter, unenriched)  # noqa: E501
        172708,  # Cake, pudding-type, white, enriched, dry mix - duplicate of 175054 (Cake, pudding-type, white, unenriched, dry mix)  # noqa: E501
        174947,  # Cake, yellow, enriched, dry mix - duplicate of 175055 (Cake, yellow, unenriched, dry mix)  # noqa: E501
        2710354,  # Candy, caramel - duplicate of 167974 (Candies, caramels)
        2710360,  # Candy, hard - duplicate of 167990 (Candies, hard)
        2710353,  # Candy, marshmallow - duplicate of 167995 (Candies, marshmallows)
        2710339,  # White chocolate candy - duplicate of 167571 (Candies, white chocolate)  # noqa: E501
        2710188,  # Canola oil - duplicate of 748278 (Oil, canola)
        169338,  # Cardoon, cooked, boiled, drained, with salt - duplicate of 169982 (Cardoon, cooked, boiled, drained, without salt)  # noqa: E501
        169339,  # Carrots, cooked, boiled, drained, with salt - duplicate of 170394 (Carrots, cooked, boiled, drained, without salt)  # noqa: E501
        168519,  # Carrots, frozen, cooked, boiled, drained, with salt - duplicate of 169984 (Carrots, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        168520,  # Cauliflower, cooked, boiled, drained, with salt - duplicate of 170397 (Cauliflower, cooked, boiled, drained, without salt)  # noqa: E501
        168521,  # Cauliflower, frozen, cooked, boiled, drained, with salt - duplicate of 170399 (Cauliflower, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        169391,  # Cauliflower, green, cooked, with salt - duplicate of 169390 (Cauliflower, green, cooked, no salt added)  # noqa: E501
        169341,  # Celeriac, cooked, boiled, drained, with salt - duplicate of 169987 (Celeriac, cooked, boiled, drained, without salt)  # noqa: E501
        169342,  # Celery, cooked, boiled, drained, with salt - duplicate of 169989 (Celery, cooked, boiled, drained, without salt)  # noqa: E501
        173915,  # Cereals, CREAM OF WHEAT, regular (10 minute), cooked with water, with salt - duplicate of 171657 (Cereals, CREAM OF WHEAT, regular (10 minute), cooked with water, without salt)  # noqa: E501
        171666,  # Cereals, WHEATENA, cooked with water - duplicate of 171676 (Cereals, WHEATENA, cooked with water, with salt)  # noqa: E501
        171671,  # Cereals, corn grits, white, regular and quick, enriched, cooked with water, with salt - duplicate of 171655 (Cereals, corn grits, white, regular and quick, enriched, cooked with water, without salt)  # noqa: E501
        171673,  # Cereals, corn grits, yellow, regular, quick, enriched, cooked with water, with salt - duplicate of 171672 (Cereals, corn grits, yellow, regular and quick, enriched, cooked with water, without salt)  # noqa: E501
        171677,  # Cereals, whole wheat hot natural cereal, cooked with water, with salt - duplicate of 171668 (Cereals, whole wheat hot natural cereal, cooked with water, without salt)  # noqa: E501
        169343,  # Chard, swiss, cooked, boiled, drained, with salt - duplicate of 170401 (Chard, swiss, cooked, boiled, drained, without salt)  # noqa: E501
        169344,  # Chayote, fruit, cooked, boiled, drained, with salt - duplicate of 170403 (Chayote, fruit, cooked, boiled, drained, without salt)  # noqa: E501
        2705706,  # Cheese, Brick - duplicate of 172176 (Cheese, brick)
        2705708,  # Cheese, Brie - duplicate of 172177 (Cheese, brie)
        2705707,  # Cheese, Camembert - duplicate of 172178 (Cheese, camembert)
        2705709,  # Cheese, Cheddar - duplicate of 328637 (Cheese, cheddar)
        2705711,  # Cheese, Cheddar, nonfat or fat free - duplicate of 171295 (Cheese, cheddar, nonfat or fat free)  # noqa: E501
        2705712,  # Cheese, Colby - duplicate of 173416 (Cheese, colby)
        2705714,  # Cheese, Feta - duplicate of 173420 (Cheese, feta)
        2705715,  # Cheese, Fontina - duplicate of 170843 (Cheese, fontina)
        2705718,  # Cheese, Gruyere - duplicate of 171242 (Cheese, gruyere)
        2705719,  # Cheese, Limburger - duplicate of 171243 (Cheese, limburger)
        2705742,  # Cheese, Mexican blend, reduced fat - duplicate of 172216 (Cheese, Mexican, blend, reduced fat)  # noqa: E501
        2705720,  # Cheese, Monterey - duplicate of 170844 (Cheese, monterey)
        2705726,  # Cheese, Muenster - duplicate of 171245 (Cheese, muenster)
        2705729,  # Cheese, Parmesan, dry grated, reduced fat - duplicate of 173452 (Cheese, parmesan, dry grated, reduced fat)  # noqa: E501
        2705730,  # Cheese, Parmesan, hard - duplicate of 170848 (Cheese, parmesan, hard)  # noqa: E501
        2705733,  # Cheese, Provolone - duplicate of 170850 (Cheese, provolone)
        2705754,  # Cheese, cottage, salted, dry curd - duplicate of 2705753 (Cheese, cottage, dry curd)  # noqa: E501
        2705769,  # Cream cheese, fat free - duplicate of 172207 (Cheese, cream, fat free)  # noqa: E501
        173799,  # Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, with salt - duplicate of 173757 (Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt)  # noqa: E501
        168522,  # Chrysanthemum, garland, cooked, boiled, drained, with salt - duplicate of 170405 (Chrysanthemum, garland, cooked, boiled, drained, without salt)  # noqa: E501
        2709164,  # Clementine, raw - duplicate of 168195 (Clementines, raw)
        2710182,  # Coconut oil - duplicate of 330458 (Oil, coconut)
        168523,  # Collards, cooked, boiled, drained, with salt - duplicate of 170407 (Collards, cooked, boiled, drained, without salt)  # noqa: E501
        168524,  # Collards, frozen, chopped, cooked, boiled, drained, with salt - duplicate of 169996 (Collards, frozen, chopped, cooked, boiled, drained, without salt)  # noqa: E501
        174950,  # Cookies, butter, commercially prepared, enriched - duplicate of 172819 (Cookies, butter, commercially prepared, unenriched)  # noqa: E501
        172716,  # Cookies, chocolate chip, commercially prepared, regular, higher fat, enriched - duplicate of 172820 (Cookies, chocolate chip, commercially prepared, regular, higher fat, unenriched)  # noqa: E501
        169694,  # Corn flour, masa, enriched, white - duplicate of 169696 (Corn flour, masa, unenriched, white)  # noqa: E501
        2710183,  # Corn oil - duplicate of 748323 (Oil, corn)
        168540,  # Corn, sweet, white, cooked, boiled, drained, with salt - duplicate of 168539 (Corn, sweet, white, cooked, boiled, drained, without salt)  # noqa: E501
        169364,  # Corn, sweet, white, frozen, kernels cut off cob, boiled, drained, with salt - duplicate of 168545 (Corn, sweet, white, frozen, kernels cut off cob, boiled, drained, without salt)  # noqa: E501
        169367,  # Corn, sweet, white, frozen, kernels on cob, cooked, boiled, drained, with salt - duplicate of 169366 (Corn, sweet, white, frozen, kernels on cob, cooked, boiled, drained, without salt)  # noqa: E501
        168525,  # Corn, sweet, yellow, cooked, boiled, drained, with salt - duplicate of 169999 (Corn, sweet, yellow, cooked, boiled, drained, without salt)  # noqa: E501
        169348,  # Corn, sweet, yellow, frozen, kernels, cut off cob, boiled, drained, with salt - duplicate of 168399 (Corn, sweet, yellow, frozen, kernels cut off cob, boiled, drained, without salt)  # noqa: E501
        169349,  # Corn, sweet, yellow, frozen, kernels on cob, cooked, boiled, drained, with salt - duplicate of 168401 (Corn, sweet, yellow, frozen, kernels on cob, cooked, boiled, drained, without salt)  # noqa: E501
        168922,  # Cornmeal, degermed, enriched, white - duplicate of 172015 (Cornmeal, degermed, unenriched, white)  # noqa: E501
        168867,  # Cornmeal, degermed, enriched, yellow - duplicate of 168929 (Cornmeal, degermed, unenriched, yellow)  # noqa: E501
        168526,  # Cowpeas (blackeyes), immature seeds, cooked, boiled, drained, with salt - duplicate of 168402 (Cowpeas (blackeyes), immature seeds, cooked, boiled, drained, without salt)  # noqa: E501
        168527,  # Cowpeas (blackeyes), immature seeds, frozen, cooked, boiled, drained, with salt - duplicate of 168404 (Cowpeas (blackeyes), immature seeds, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        175251,  # Cowpeas, catjang, mature seeds, cooked, boiled, with salt - duplicate of 175209 (Cowpeas, catjang, mature seeds, cooked, boiled, without salt)  # noqa: E501
        175252,  # Cowpeas, common (blackeyes, crowder, southern), mature seeds, cooked, boiled, with salt - duplicate of 173759 (Cowpeas, common (blackeyes, crowder, southern), mature seeds, cooked, boiled, without salt)  # noqa: E501
        168529,  # Cowpeas, leafy tips, cooked, boiled, drained, with salt - duplicate of 168406 (Cowpeas, leafy tips, cooked, boiled, drained, without salt)  # noqa: E501
        168528,  # Cowpeas, young pods with seeds, cooked, boiled, drained, with salt - duplicate of 169221 (Cowpeas, young pods with seeds, cooked, boiled, drained, without salt)  # noqa: E501
        174977,  # Crackers, melba toast, plain - duplicate of 172822 (Crackers, melba toast, plain, without salt)  # noqa: E501
        2708163,  # Crackers, rice - duplicate of 173161 (Rice crackers)
        169350,  # Cress, garden, cooked, boiled, drained, with salt - duplicate of 168408 (Cress, garden, cooked, boiled, drained, without salt)  # noqa: E501
        2707679,  # Croissant, cheese - duplicate of 174989 (Croissants, cheese)
        169351,  # Dandelion greens, cooked, boiled, drained, with salt - duplicate of 169227 (Dandelion greens, cooked, boiled, drained, without salt)  # noqa: E501
        172753,  # Danish pastry, cinnamon, enriched - duplicate of 172824 (Danish pastry, cinnamon, unenriched)  # noqa: E501
        169371,  # Dock, cooked, boiled, drained, with salt - duplicate of 170077 (Dock, cooked, boiled, drained, without salt)  # noqa: E501
        2710212,  # Ranch dressing - duplicate of 2758988 (Dressing, Ranch)
        2710233,  # Honey mustard dressing, fat free - duplicate of 171046 (Dressing, honey mustard, fat-free)  # noqa: E501
        168531,  # Drumstick leaves, cooked, boiled, drained, with salt - duplicate of 168417 (Drumstick leaves, cooked, boiled, drained, without salt)  # noqa: E501
        168532,  # Drumstick pods, cooked, boiled, drained, with salt - duplicate of 170484 (Drumstick pods, cooked, boiled, drained, without salt)  # noqa: E501
        2705699,  # Dulce de leche - duplicate of 173461 (Dulce de Leche)
        170893,  # Egg, whole, raw, frozen, salted, pasteurized - duplicate of 323604 (Egg, whole, raw, frozen, pasteurized)  # noqa: E501
        173436,  # Egg, yolk, raw, frozen, salted, pasteurized - duplicate of 329596 (Egg, yolk, raw, frozen, pasteurized)  # noqa: E501
        169352,  # Eggplant, cooked, boiled, drained, with salt - duplicate of 169229 (Eggplant, cooked, boiled, drained, without salt)  # noqa: E501
        175063,  # English muffins, plain, enriched, without calcium propionate(includes sourdough) - duplicate of 173238 (English muffins, plain, unenriched, without calcium propionate (includes sourdough))  # noqa: E501
        2707744,  # Muffin, English, whole grain white - duplicate of 174093 (English muffins, whole grain white)  # noqa: E501
        2709779,  # Fennel bulb, raw - duplicate of 2747655 (Fennel, bulb, raw)
        2709235,  # Fig, raw - duplicate of 173021 (Figs, raw)
        175135,  # Fish, salmon, chum, canned, drained solids with bone - duplicate of 174224 (Fish, salmon, chum, canned, without salt, drained solids with bone)  # noqa: E501
        173708,  # Fish, tuna, light, canned in oil, drained solids - duplicate of 174227 (Fish, tuna, light, canned in oil, without salt, drained solids)  # noqa: E501
        334194,  # Fish, tuna, light, canned in water, drained solids - duplicate of 171986 (Fish, tuna, light, canned in water, without salt, drained solids)  # noqa: E501
        175157,  # Fish, tuna, white, canned in oil, drained solids - duplicate of 171987 (Fish, tuna, white, canned in oil, without salt, drained solids)  # noqa: E501
        175158,  # Fish, tuna, white, canned in water, drained solids - duplicate of 171988 (Fish, tuna, white, canned in water, without salt, drained solids)  # noqa: E501
        168446,  # Potato flour - duplicate of 2261422 (Flour, potato)
        168898,  # Rice flour, brown - duplicate of 1104812 (Flour, rice, brown)
        169714,  # Rice flour, white, unenriched - duplicate of 790214 (Flour, rice, white, unenriched)  # noqa: E501
        174275,  # Soy flour, defatted - duplicate of 1104705 (Flour, soy, defatted)
        789951,  # Flour, wheat, all-purpose, enriched, unbleached - duplicate of 790018 (Flour, wheat, all-purpose, unenriched, unbleached)  # noqa: E501
        2705453,  # Frozen yogurt, chocolate - duplicate of 168104 (Frozen yogurts, chocolate)  # noqa: E501
        2705455,  # Frozen yogurt, soft serve, chocolate - duplicate of 168848 (Frozen yogurts, chocolate, soft-serve)  # noqa: E501
        2705454,  # Frozen yogurt, soft serve, vanilla - duplicate of 168815 (Frozen yogurts, vanilla, soft-serve)  # noqa: E501
        168530,  # Gourd, dishcloth (towelgourd), cooked, boiled, drained, with salt - duplicate of 168415 (Gourd, dishcloth (towelgourd), cooked, boiled, drained, without salt)  # noqa: E501
        169353,  # Gourd, white-flowered (calabash), cooked, boiled, drained, with salt - duplicate of 169233 (Gourd, white-flowered (calabash), cooked, boiled, drained, without salt)  # noqa: E501
        2709797,  # Green peas, raw - duplicate of 170419 (Peas, green, raw)
        2709241,  # Honeydew melon, raw - duplicate of 2710816 (Melons, honeydew, raw)
        2710174,  # Horseradish sauce - duplicate of 171833 (Sauce, horseradish)
        175253,  # Hyacinth beans, mature seeds, cooked, boiled, with salt - duplicate of 175211 (Hyacinth beans, mature seeds, cooked, boiled, without salt)  # noqa: E501
        168533,  # Hyacinth-beans, immature seeds, cooked, boiled, drained, with salt - duplicate of 169235 (Hyacinth-beans, immature seeds, cooked, boiled, drained, without salt)  # noqa: E501
        2705632,  # Ice cream, chocolate - duplicate of 168809 (Ice creams, chocolate)
        2705630,  # Ice cream, vanilla - duplicate of 167575 (Ice creams, vanilla)
        2705666,  # Light ice cream, chocolate - duplicate of 167585 (Ice creams, chocolate, light)  # noqa: E501
        2705665,  # Light ice cream, vanilla - duplicate of 167572 (Ice creams, vanilla, light)  # noqa: E501
        2710300,  # Jelly - duplicate of 169642 (Jellies)
        169354,  # Jute, potherb, cooked, boiled, drained, with salt - duplicate of 168420 (Jute, potherb, cooked, boiled, drained, without salt)  # noqa: E501
        169355,  # Kale, cooked, boiled, drained, with salt - duplicate of 169238 (Kale, cooked, boiled, drained, without salt)  # noqa: E501
        169356,  # Kale, frozen, cooked, boiled, drained, with salt - duplicate of 326196 (Kale, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        169357,  # Kohlrabi, cooked, boiled, drained, with salt - duplicate of 168425 (Kohlrabi, cooked, boiled, drained, without salt)  # noqa: E501
        2709167,  # Kumquat, raw - duplicate of 168154 (Kumquats, raw)
        168534,  # Lambsquarters, cooked, boiled, drained, with salt - duplicate of 169245 (Lambsquarters, cooked, boiled, drained, without salt)  # noqa: E501
        168535,  # Leeks, (bulb and lower leaf-portion), cooked, boiled, drained, with salt - duplicate of 168426 (Leeks, (bulb and lower leaf-portion), cooked, boiled, drained, without salt)  # noqa: E501
        175254,  # Lentils, mature seeds, cooked, boiled, with salt - duplicate of 172421 (Lentils, mature seeds, cooked, boiled, without salt)  # noqa: E501
        168551,  # Lentils, sprouted, cooked, stir-fried, with salt - duplicate of 168428 (Lentils, sprouted, cooked, stir-fried, without salt)  # noqa: E501
        169249,  # Lettuce, green leaf, raw - duplicate of 2346391 (Lettuce, leaf, green, raw)  # noqa: E501
        168431,  # Lettuce, red leaf, raw - duplicate of 2346390 (Lettuce, leaf, red, raw)  # noqa: E501
        169316,  # Lima beans, immature seeds, cooked, boiled, drained, with salt - duplicate of 169135 (Lima beans, immature seeds, cooked, boiled, drained, without salt)  # noqa: E501
        169318,  # Lima beans, immature seeds, frozen, baby, cooked, boiled, drained, with salt - duplicate of 169956 (Lima beans, immature seeds, frozen, baby, cooked, boiled, drained, without salt)  # noqa: E501
        168498,  # Lima beans, immature seeds, frozen, fordhook, cooked, boiled, drained, with salt - duplicate of 169954 (Lima beans, immature seeds, frozen, fordhook, cooked, boiled, drained, without salt)  # noqa: E501
        173802,  # Lima beans, large, mature seeds, cooked, boiled, with salt - duplicate of 174253 (Lima beans, large, mature seeds, cooked, boiled, without salt)  # noqa: E501
        173803,  # Lima beans, thin seeded (baby), mature seeds, cooked, boiled, with salt - duplicate of 172422 (Lima beans, thin seeded (baby), mature seeds, cooked, boiled, without salt)  # noqa: E501
        2709170,  # Lime, raw - duplicate of 168155 (Limes, raw)
        168536,  # Lotus root, cooked, boiled, drained, with salt - duplicate of 168430 (Lotus root, cooked, boiled, drained, without salt)  # noqa: E501
        173804,  # Lupins, mature seeds, cooked, boiled, with salt - duplicate of 172424 (Lupins, mature seeds, cooked, boiled, without salt)  # noqa: E501
        2709242,  # Mango, raw - duplicate of 169910 (Mangos, raw)
        172346,  # Margarine, regular, 80% fat, composite, stick, with salt - duplicate of 173585 (Margarine, regular, 80% fat, composite, stick, without salt)  # noqa: E501
        171435,  # Margarine, regular, 80% fat, composite, stick, with salt, with added vitamin D - duplicate of 171040 (Margarine, regular, 80% fat, composite, stick, without salt, with added vitamin D)  # noqa: E501
        172347,  # Margarine, regular, 80% fat, composite, tub, with salt - duplicate of 172349 (Margarine, regular, 80% fat, composite, tub, without salt)  # noqa: E501
        171039,  # Margarine-like vegetable-oil spread, stick/tub/bottle, 60% fat, with added vitamin D - duplicate of 171041 (Margarine-like, vegetable oil spread, 60% fat, stick/tub/bottle, without salt, with added vitamin D)  # noqa: E501
        172354,  # Margarine-like, vegetable oil spread, 20% fat, with salt - duplicate of 172355 (Margarine-like, vegetable oil spread, 20% fat, without salt)  # noqa: E501
        173583,  # Margarine-like, vegetable oil spread, 60% fat, stick/tub/bottle, with salt - duplicate of 172350 (Margarine-like, vegetable oil spread, 60% fat, stick/tub/bottle, without salt)  # noqa: E501
        2710204,  # Mayonnaise, regular - duplicate of 2758986 (Mayonnaise, Regular)
        2710221,  # Mayonnaise, reduced fat,  with olive oil - duplicate of 171443 (Mayonnaise, reduced fat, with olive oil)  # noqa: E501
        2710222,  # Mayonnaise-type salad dressing, light - duplicate of 171444 (Salad dressing, mayonnaise-type, light)  # noqa: E501
        2707472,  # Meatball, meatless - duplicate of 169067 (Meatballs, meatless)
        2705402,  # Milk, condensed, sweetened - duplicate of 2758990 (Sweetened condensed milk)  # noqa: E501
        2707509,  # Mixed nuts, without peanuts, salted - duplicate of 2707510 (Mixed nuts, without peanuts, unsalted)  # noqa: E501
        173805,  # Mothbeans, mature seeds, cooked, boiled, with salt - duplicate of 172426 (Mothbeans, mature seeds, cooked, boiled, without salt)  # noqa: E501
        168552,  # Mountain yam, hawaii, cooked, steamed, with salt - duplicate of 168433 (Mountain yam, hawaii, cooked, steamed, without salt)  # noqa: E501
        2707741,  # Muffin, English, whole wheat - duplicate of 172762 (Muffins, English, whole-wheat)  # noqa: E501
        2707840,  # Muffin, oat bran - duplicate of 172769 (Muffins, oat bran)
        175255,  # Mung beans, mature seeds, cooked, boiled, with salt - duplicate of 174257 (Mung beans, mature seeds, cooked, boiled, without salt)  # noqa: E501
        168499,  # Mung beans, mature seeds, sprouted, cooked, boiled, drained, with salt - duplicate of 169137 (Mung beans, mature seeds, sprouted, cooked, boiled, drained, without salt)  # noqa: E501
        175256,  # Mungo beans, mature seeds, cooked, boiled, with salt - duplicate of 172427 (Mungo beans, mature seeds, cooked, boiled, without salt)  # noqa: E501
        170097,  # Mushrooms, shiitake, cooked, with salt - duplicate of 168437 (Mushrooms, shiitake, cooked, without salt)  # noqa: E501
        168537,  # Mushrooms, white, cooked, boiled, drained, with salt - duplicate of 169252 (Mushrooms, white, cooked, boiled, drained, without salt)  # noqa: E501
        170503,  # Mustard greens, cooked, boiled, drained, with salt - duplicate of 169257 (Mustard greens, cooked, boiled, drained, without salt)  # noqa: E501
        170504,  # Mustard greens, frozen, cooked, boiled, drained, with salt - duplicate of 169259 (Mustard greens, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170505,  # Mustard spinach, (tendergreen), cooked, boiled, drained, with salt - duplicate of 168439 (Mustard spinach, (tendergreen), cooked, boiled, drained, without salt)  # noqa: E501
        2709245,  # Nectarine, raw - duplicate of 327357 (Nectarines, raw)
        170506,  # New zealand spinach, cooked, boiled, drained, with salt - duplicate of 168441 (New Zealand spinach, cooked, boiled, drained, without salt)  # noqa: E501
        169731,  # Noodles, egg, dry, enriched - duplicate of 169755 (Noodles, egg, dry, unenriched)  # noqa: E501
        2710187,  # Peanut oil - duplicate of 1750348 (Oil, peanut)
        2710189,  # Safflower oil - duplicate of 1750350 (Oil, safflower)
        2710191,  # Soybean oil - duplicate of 748366 (Oil, soybean)
        2710192,  # Sunflower oil - duplicate of 1750349 (Oil, sunflower)
        2710193,  # Walnut oil - duplicate of 171030 (Oil, walnut)
        2710194,  # Wheat germ oil - duplicate of 171014 (Oil, wheat germ)
        170098,  # Okra, cooked, boiled, drained, with salt - duplicate of 169261 (Okra, cooked, boiled, drained, without salt)  # noqa: E501
        170099,  # Okra, frozen, cooked, boiled, drained, with salt - duplicate of 169263 (Okra, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170100,  # Onions, cooked, boiled, drained, with salt - duplicate of 170001 (Onions, cooked, boiled, drained, without salt)  # noqa: E501
        170101,  # Onions, frozen, chopped, cooked, boiled, drained, with salt - duplicate of 170411 (Onions, frozen, chopped, cooked, boiled, drained, without salt)  # noqa: E501
        170507,  # Onions, frozen, whole, cooked, boiled, drained, with salt - duplicate of 170413 (Onions, frozen, whole, cooked, boiled, drained, without salt)  # noqa: E501
        172776,  # Pancakes, whole-wheat, dry mix, incomplete - duplicate of 171853 (Pancakes, whole wheat, dry mix, incomplete)  # noqa: E501
        2709246,  # Papaya, raw - duplicate of 169926 (Papayas, raw)
        170508,  # Parsnips, cooked, boiled, drained, with salt - duplicate of 170009 (Parsnips, cooked, boiled, drained, without salt)  # noqa: E501
        169736,  # Pasta, dry, enriched - duplicate of 168927 (Pasta, dry, unenriched)
        2758999,  # Pasta, dry, whole grain, spaghetti - duplicate of 2759000 (Pasta, dry, whole grain, spaghetti )  # noqa: E501
        2262072,  # Peanut butter, creamy - duplicate of 2758989 (Peanut butter, Creamy)
        174265,  # Peanut butter, chunk style, with salt - duplicate of 172469 (Peanut butter, chunk style, without salt)  # noqa: E501
        324860,  # Peanut butter, smooth style, with salt - duplicate of 172470 (Peanut butter, smooth style, without salt)  # noqa: E501
        174262,  # Peanuts, all types, dry-roasted, with salt - duplicate of 173806 (Peanuts, all types, dry-roasted, without salt)  # noqa: E501
        174261,  # Peanuts, all types, oil-roasted, with salt - duplicate of 175258 (Peanuts, all types, oil-roasted, without salt)  # noqa: E501
        172431,  # Peanuts, spanish, oil-roasted, with salt - duplicate of 173807 (Peanuts, spanish, oil-roasted, without salt)  # noqa: E501
        172433,  # Peanuts, valencia, oil-roasted, with salt - duplicate of 173808 (Peanuts, valencia, oil-roasted, without salt)  # noqa: E501
        174264,  # Peanuts, virginia, oil-roasted, with salt - duplicate of 173809 (Peanuts, virginia, oil-roasted, without salt)  # noqa: E501
        2709255,  # Pear, Asian, raw - duplicate of 168177 (Pears, asian, raw)
        2709254,  # Pear, raw - duplicate of 169118 (Pears, raw)
        170513,  # Peas and carrots, frozen, cooked, boiled, drained, with salt - duplicate of 170018 (Peas and carrots, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170514,  # Peas and onions, frozen, cooked, boiled, drained, with salt - duplicate of 170021 (Peas and onions, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170510,  # Peas, edible-podded, frozen, cooked, boiled, drained, with salt - duplicate of 170418 (Peas, edible-podded, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170102,  # Peas, green, cooked, boiled, drained, with salt - duplicate of 170420 (Peas, green, cooked, boiled, drained, without salt)  # noqa: E501
        170105,  # Peas, green, frozen, cooked, boiled, drained, with salt - duplicate of 170017 (Peas, green, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170511,  # Peas, mature seeds, sprouted, cooked, boiled, drained, with salt - duplicate of 170423 (Peas, mature seeds, sprouted, cooked, boiled, drained, without salt)  # noqa: E501
        175257,  # Peas, split, mature seeds, cooked, boiled, with salt - duplicate of 172429 (Peas, split, mature seeds, cooked, boiled, without salt)  # noqa: E501
        2709802,  # Peppers, banana, raw - duplicate of 169394 (Pepper, banana, raw)
        170109,  # Peppers, sweet, green, cooked, boiled, drained, with salt - duplicate of 170428 (Peppers, sweet, green, cooked, boiled, drained, without salt)  # noqa: E501
        170515,  # Peppers, sweet, red, cooked, boiled, drained, with salt - duplicate of 170110 (Peppers, sweet, red, cooked, boiled, drained, without salt)  # noqa: E501
        168549,  # Peppers, sweet, red, frozen, chopped, boiled, drained, with salt - duplicate of 168548 (Peppers, sweet, red, frozen, chopped, boiled, drained, without salt)  # noqa: E501
        175024,  # Pie crust, standard-type, frozen, ready-to-bake, enriched - duplicate of 175065 (Pie crust, standard-type, frozen, ready-to-bake, unenriched)  # noqa: E501
        172472,  # Pigeon peas (red gram), mature seeds, cooked, boiled, with salt - duplicate of 172437 (Pigeon peas (red gram), mature seeds, cooked, boiled, without salt)  # noqa: E501
        170517,  # Pigeonpeas, immature seeds, cooked, boiled, drained, with salt - duplicate of 170430 (Pigeonpeas, immature seeds, cooked, boiled, drained, without salt)  # noqa: E501
        2709265,  # Plum, raw - duplicate of 169949 (Plums, raw)
        170518,  # Pokeberry shoots, (poke), cooked, boiled, drained, with salt - duplicate of 170433 (Pokeberry shoots, (poke), cooked, boiled, drained, without salt)  # noqa: E501
        2709267,  # Pomegranate, raw - duplicate of 169134 (Pomegranates, raw)
        172792,  # Popovers, dry mix, enriched - duplicate of 175066 (Popovers, dry mix, unenriched)  # noqa: E501
        2709552,  # Potato pancake - duplicate of 170092 (Potato pancakes)
        170111,  # Potatoes, baked, flesh and skin, with salt - duplicate of 170093 (Potatoes, baked, flesh and skin, without salt)  # noqa: E501
        170112,  # Potatoes, baked, flesh, with salt - duplicate of 170033 (Potatoes, baked, flesh, without salt)  # noqa: E501
        170114,  # Potatoes, boiled, cooked in skin, flesh, with salt - duplicate of 170438 (Potatoes, boiled, cooked in skin, flesh, without salt)  # noqa: E501
        170519,  # Potatoes, boiled, cooked in skin, skin, with salt - duplicate of 170439 (Potatoes, boiled, cooked in skin, skin, without salt)  # noqa: E501
        170520,  # Potatoes, boiled, cooked without skin, flesh, with salt - duplicate of 170440 (Potatoes, boiled, cooked without skin, flesh, without salt)  # noqa: E501
        170444,  # Potatoes, canned, drained solids - duplicate of 169084 (Potatoes, canned, drained solids, no salt added)  # noqa: E501
        170116,  # Potatoes, frozen, whole, cooked, boiled, drained, with salt - duplicate of 170049 (Potatoes, frozen, whole, cooked, boiled, drained, without salt)  # noqa: E501
        170094,  # Potatoes, microwaved, cooked in skin, flesh and skin, without salt - duplicate of 170521 (Potatoes, microwaved, cooked, in skin, flesh and skin, with salt)  # noqa: E501
        170522,  # Potatoes, microwaved, cooked in skin, flesh, with salt - duplicate of 170441 (Potatoes, microwaved, cooked in skin, flesh, without salt)  # noqa: E501
        2705694,  # Pudding, chocolate, ready-to-eat - duplicate of 168778 (Puddings, chocolate, ready-to-eat)  # noqa: E501
        2705696,  # Pudding, tapioca, ready-to-eat - duplicate of 169614 (Puddings, tapioca, ready-to-eat)  # noqa: E501
        170119,  # Pumpkin, flowers, cooked, boiled, drained, with salt - duplicate of 169271 (Pumpkin flowers, cooked, boiled, drained, without salt)  # noqa: E501
        170120,  # Pumpkin leaves, cooked, boiled, drained, with salt - duplicate of 168447 (Pumpkin leaves, cooked, boiled, drained, without salt)  # noqa: E501
        170527,  # Pumpkin, canned, with salt - duplicate of 168450 (Pumpkin, canned, without salt)  # noqa: E501
        170526,  # Pumpkin, cooked, boiled, drained, with salt - duplicate of 168449 (Pumpkin, cooked, boiled, drained, without salt)  # noqa: E501
        170121,  # Purslane, cooked, boiled, drained, with salt - duplicate of 169275 (Purslane, cooked, boiled, drained, without salt)  # noqa: E501
        170122,  # Radishes, oriental, cooked, boiled, drained, with salt - duplicate of 168452 (Radishes, oriental, cooked, boiled, drained, without salt)  # noqa: E501
        2708422,  # Rice, white, cooked, glutinous - duplicate of 169711 (Rice, white, glutinous, unenriched, cooked)  # noqa: E501
        169708,  # Rice, white, long-grain, parboiled, enriched, cooked - duplicate of 169759 (Rice, white, long-grain, parboiled, unenriched, cooked)  # noqa: E501
        169707,  # Rice, white, long-grain, parboiled, enriched, dry - duplicate of 169758 (Rice, white, long-grain, parboiled, unenriched, dry)  # noqa: E501
        168877,  # Rice, white, long-grain, regular, raw, enriched - duplicate of 169756 (Rice, white, long-grain, regular, raw, unenriched)  # noqa: E501
        168880,  # Rice, white, medium-grain, enriched, cooked - duplicate of 168930 (Rice, white, medium-grain, cooked, unenriched)  # noqa: E501
        168879,  # Rice, white, medium-grain, raw, enriched - duplicate of 169760 (Rice, white, medium-grain, raw, unenriched)  # noqa: E501
        168882,  # Rice, white, short-grain, enriched, cooked - duplicate of 168932 (Rice, white, short-grain, cooked, unenriched)  # noqa: E501
        2707767,  # Roll, pumpernickel - duplicate of 168126 (Rolls, pumpernickel)
        2709804,  # Rutabaga, raw - duplicate of 168454 (Rutabagas, raw)
        170528,  # Rutabagas, cooked, boiled, drained, with salt - duplicate of 168455 (Rutabagas, cooked, boiled, drained, without salt)  # noqa: E501
        171020,  # Salad dressing, french dressing, commercial, regular, without salt - duplicate of 171414 (Salad dressing, french dressing, commercial, regular)  # noqa: E501
        171021,  # Salad dressing, french dressing, reduced fat, without salt - duplicate of 171404 (Salad dressing, french dressing, reduced fat)  # noqa: E501
        170529,  # Salsify, cooked, boiled, drained, with salt - duplicate of 169278 (Salsify, cooked, boiled, drained, without salt)  # noqa: E501
        2707447,  # Worcestershire sauce - duplicate of 171610 (Sauce, worcestershire)
        169368,  # Sesbania flower, cooked, steamed, with salt - duplicate of 169281 (Sesbania flower, cooked, steamed, without salt)  # noqa: E501
        167949,  # Snacks, corn-based, extruded, puffs or twists, cheese-flavor - duplicate of 170244 (Snacks, corn-based, extruded, puffs or twists, cheese-flavor, unenriched)  # noqa: E501
        167967,  # Snacks, rice cakes, brown rice, buckwheat - duplicate of 170251 (Snacks, rice cakes, brown rice, buckwheat, unsalted)  # noqa: E501
        169680,  # Snacks, rice cakes, brown rice, multigrain - duplicate of 170252 (Snacks, rice cakes, brown rice, multigrain, unsalted)  # noqa: E501
        167557,  # Snacks, rice cakes, brown rice, sesame seed - duplicate of 170652 (Snacks, rice cakes, brown rice, sesame seed, unsalted)  # noqa: E501
        168856,  # Snacks, sesame sticks, wheat-based, salted - duplicate of 170653 (Snacks, sesame sticks, wheat-based, unsalted)  # noqa: E501
        170654,  # Snacks, trail mix, regular, unsalted - duplicate of 167561 (Snacks, trail mix, regular)  # noqa: E501
        2707437,  # Soybean curd cheese - duplicate of 169083 (Soybean, curd cheese)
        170530,  # Soybeans, green, cooked, boiled, drained, with salt - duplicate of 169283 (Soybeans, green, cooked, boiled, drained, without salt)  # noqa: E501
        169369,  # Soybeans, mature seeds, sprouted, cooked, steamed, with salt - duplicate of 168460 (Soybeans, mature seeds, sprouted, cooked, steamed)  # noqa: E501
        169370,  # Soybeans, mature seeds, sprouted, cooked, stir-fried, with salt - duplicate of 168461 (Soybeans, mature seeds, sprouted, cooked, stir-fried)  # noqa: E501
        170531,  # Spinach, cooked, boiled, drained, with salt - duplicate of 168463 (Spinach, cooked, boiled, drained, without salt)  # noqa: E501
        170124,  # Spinach, frozen, chopped or leaf, cooked, boiled, drained, with salt - duplicate of 169288 (Spinach, frozen, chopped or leaf, cooked, boiled, drained, without salt)  # noqa: E501
        170125,  # Squash, summer, all varieties, cooked, boiled, drained, with salt - duplicate of 170488 (Squash, summer, all varieties, cooked, boiled, drained, without salt)  # noqa: E501
        170126,  # Squash, summer, crookneck and straightneck, cooked, boiled, drained, with salt - duplicate of 168465 (Squash, summer, crookneck and straightneck, cooked, boiled, drained, without salt)  # noqa: E501
        170532,  # Squash, summer, crookneck and straightneck, frozen, cooked, boiled, drained, with salt - duplicate of 168468 (Squash, summer, crookneck and straightneck, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170533,  # Squash, summer, scallop, cooked, boiled, drained, with salt - duplicate of 169290 (Squash, summer, scallop, cooked, boiled, drained, without salt)  # noqa: E501
        170534,  # Squash, summer, zucchini, includes skin, cooked, boiled, drained, with salt - duplicate of 169292 (Squash, summer, zucchini, includes skin, cooked, boiled, drained, without salt)  # noqa: E501
        170535,  # Squash, summer, zucchini, includes skin, frozen, cooked, boiled, drained, with salt - duplicate of 168470 (Squash, summer, zucchini, includes skin, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170128,  # Squash, winter, acorn, cooked, baked, with salt - duplicate of 169293 (Squash, winter, acorn, cooked, baked, without salt)  # noqa: E501
        170129,  # Squash, winter, acorn, cooked, boiled, mashed, with salt - duplicate of 169294 (Squash, winter, acorn, cooked, boiled, mashed, without salt)  # noqa: E501
        170127,  # Squash, winter, all varieties, cooked, baked, with salt - duplicate of 170490 (Squash, winter, all varieties, cooked, baked, without salt)  # noqa: E501
        170130,  # Squash, winter, butternut, cooked, baked, with salt - duplicate of 169296 (Squash, winter, butternut, cooked, baked, without salt)  # noqa: E501
        170536,  # Squash, winter, butternut, frozen, cooked, boiled, with salt - duplicate of 168474 (Squash, winter, butternut, frozen, cooked, boiled, without salt)  # noqa: E501
        170537,  # Squash, winter, hubbard, baked, with salt - duplicate of 168476 (Squash, winter, hubbard, baked, without salt)  # noqa: E501
        170538,  # Squash, winter, hubbard, cooked, boiled, mashed, with salt - duplicate of 169297 (Squash, winter, hubbard, cooked, boiled, mashed, without salt)  # noqa: E501
        170539,  # Squash, winter, spaghetti, cooked, boiled, drained, or baked, with salt - duplicate of 169299 (Squash, winter, spaghetti, cooked, boiled, drained, or baked, without salt)  # noqa: E501
        170540,  # Succotash, (corn and limas), cooked, boiled, drained, with salt - duplicate of 168477 (Succotash, (corn and limas), cooked, boiled, drained, without salt)  # noqa: E501
        170131,  # Succotash, (corn and limas), frozen, cooked, boiled, drained, with salt - duplicate of 168481 (Succotash, (corn and limas), frozen, cooked, boiled, drained, without salt)  # noqa: E501
        2710260,  # Sugar, brown - duplicate of 168833 (Sugars, brown)
        2709727,  # Sun-dried tomatoes - duplicate of 168567 (Tomatoes, sun-dried)
        170133,  # Sweet potato leaves, cooked, steamed, with salt - duplicate of 169304 (Sweet potato leaves, cooked, steamed, without salt)  # noqa: E501
        170134,  # Sweet potato, cooked, baked in skin, flesh, with salt - duplicate of 168483 (Sweet potato, cooked, baked in skin, flesh, without salt)  # noqa: E501
        168484,  # Sweet potato, cooked, boiled, without skin - duplicate of 170541 (Sweet potato, cooked, boiled, without skin, with salt)  # noqa: E501
        170542,  # Sweet potato, frozen, cooked, baked, with salt - duplicate of 169307 (Sweet potato, frozen, cooked, baked, without salt)  # noqa: E501
        175067,  # Taco shells, baked, without added salt - duplicate of 172800 (Taco shells, baked)  # noqa: E501
        170544,  # Taro, leaves, cooked, steamed, with salt - duplicate of 168488 (Taro leaves, cooked, steamed, without salt)  # noqa: E501
        170135,  # Taro, shoots, cooked, with salt - duplicate of 169309 (Taro shoots, cooked, without salt)  # noqa: E501
        170136,  # Taro, tahitian, cooked, with salt - duplicate of 170455 (Taro, tahitian, cooked, without salt)  # noqa: E501
        170051,  # Tomatoes, red, ripe, canned, packed in tomato juice - duplicate of 170138 (Tomatoes, red, ripe, canned, packed in tomato juice, no salt added)  # noqa: E501
        170137,  # Tomatoes, red, ripe, cooked, with salt - duplicate of 170050 (Tomatoes, red, ripe, cooked)  # noqa: E501
        2710284,  # Topping, butterscotch or caramel - duplicate of 168841 (Toppings, butterscotch or caramel)  # noqa: E501
        175036,  # Tortillas, ready-to-bake or -fry, corn - duplicate of 173241 (Tortillas, ready-to-bake or -fry, corn, without added salt)  # noqa: E501
        168553,  # Tree fern, cooked, with salt - duplicate of 170464 (Tree fern, cooked, without salt)  # noqa: E501
        172850,  # Turkey, ground, 93% lean, 7% fat, raw - duplicate of 2514747 (Turkey, ground, 93% lean/ 7% fat, raw)  # noqa: E501
        170141,  # Turnip greens and turnips, frozen, cooked, boiled, drained, with salt - duplicate of 170062 (Turnip greens and turnips, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170139,  # Turnip greens, cooked, boiled, drained, with salt - duplicate of 170466 (Turnip greens, cooked, boiled, drained, without salt)  # noqa: E501
        170140,  # Turnip greens, frozen, cooked, boiled, drained, with salt - duplicate of 170469 (Turnip greens, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        2709809,  # Turnip, raw - duplicate of 2747674 (Turnips, raw)
        170547,  # Turnips, cooked, boiled, drained, with salt - duplicate of 170058 (Turnips, cooked, boiled, drained, without salt)  # noqa: E501
        170548,  # Turnips, frozen, cooked, boiled, drained, with salt - duplicate of 170060 (Turnips, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        170142,  # Vegetables, mixed, frozen, cooked, boiled, drained, with salt - duplicate of 170472 (Vegetables, mixed, frozen, cooked, boiled, drained, without salt)  # noqa: E501
        2707478,  # Vegetarian, fillet - duplicate of 169068 (Vegetarian fillets)
        170132,  # Water convolvulus, cooked, boiled, drained, with salt - duplicate of 169302 (Water convolvulus, cooked, boiled, drained, without salt)  # noqa: E501
        170549,  # Waxgourd, (chinese preserving melon), cooked, boiled, drained, with salt - duplicate of 170475 (Waxgourd, (chinese preserving melon), cooked, boiled, drained, without salt)  # noqa: E501
        172018,  # Wheat flour, white (industrial), 10% protein, bleached, enriched - duplicate of 172019 (Wheat flour, white (industrial), 10% protein, bleached, unenriched)  # noqa: E501
        168939,  # Wheat flour, white (industrial), 11.5% protein, bleached, enriched - duplicate of 168940 (Wheat flour, white (industrial), 11.5% protein, bleached, unenriched)  # noqa: E501
        168942,  # Wheat flour, white (industrial), 13% protein, bleached, enriched - duplicate of 172020 (Wheat flour, white (industrial), 13% protein, bleached, unenriched)  # noqa: E501
        172021,  # Wheat flour, white (industrial), 15% protein, bleached, enriched - duplicate of 172022 (Wheat flour, white (industrial), 15% protein, bleached, unenriched)  # noqa: E501
        172016,  # Wheat flour, white (industrial), 9% protein, bleached, enriched - duplicate of 172017 (Wheat flour, white (industrial), 9% protein, bleached, unenriched)  # noqa: E501
        170550,  # Winged bean, immature seeds, cooked, boiled, drained, with salt - duplicate of 170477 (Winged beans, immature seeds, cooked, boiled, drained, without salt)  # noqa: E501
        172477,  # Winged beans, mature seeds, cooked, boiled, with salt - duplicate of 172453 (Winged beans, mature seeds, cooked, boiled, without salt)  # noqa: E501
        170551,  # Yam, cooked, boiled, drained, or baked, with salt - duplicate of 170072 (Yam, cooked, boiled, drained, or baked, without salt)  # noqa: E501
        169358,  # Yambean (jicama), cooked, boiled, drained, with salt - duplicate of 170074 (Yambean (jicama), cooked, boiled, drained, without salt)  # noqa: E501
        169359,  # Yardlong bean, cooked, boiled, drained, with salt - duplicate of 169223 (Yardlong bean, cooked, boiled, drained, without salt)  # noqa: E501
        174306,  # Yardlong beans, mature seeds, cooked, boiled, with salt - duplicate of 174282 (Yardlong beans, mature seeds, cooked, boiled, without salt)  # noqa: E501
        2705430,  # Yogurt, Greek, whole milk, fruit - duplicate of 170905 (Yogurt, Greek, fruit, whole milk)  # noqa: E501
        2705422,  # Yogurt, Greek, whole milk, plain - duplicate of 2259794 (Yogurt, Greek, plain, whole milk)  # noqa: E501
        2705418,  # Yogurt, whole milk, plain - duplicate of 2259793 (Yogurt, plain, whole milk)  # noqa: E501
    ]
)

# Set of categories to skip because they correspond to FDC entries for complete dishes
# or whole meals.
SKIP_CATEGORES = frozenset(
    [
        "Burgers",
        "Burritos and tacos",
        "Eggs and omeletsFast Foods",
        "Fried rice and lo/chow mein",
        "Human milk",
        "Nutritional beverages",
        "Pizza",
        "Protein and nutritional powders",
        "Restaurant Foods",
        "Stir-fry and soy-based sauce mixtures",
    ]
)
# Set of words in a category to skip because they correspond to FDC entries for complete
# dishes or whole meals, or baby foods.
SKIP_CATEGORY_WORDS = frozenset(["baby", "dishes", "formula", "sandwich"])


@dataclass
class FDCIngredient:
    fdc_id: str
    data_type: str
    description: str
    publication_date: datetime.date
    category: str


def get_category_map(food_category_csv: str, wweia_food_category_csv: str) -> dict:
    """Create mapping of category ID to category name.

    Parameters
    ----------
    food_category_csv : str
        Path to food_category csv, exported from Food Data Central
    wweia_food_category_csv : str
        Path to wweia_food_category csv, exported from Food Data Central

    Returns
    -------
    dict
        Dict of category ID to category name mapping.
    """
    category_map = {}
    with open(food_category_csv, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            category_map[row["id"]] = row["description"]
    with open(wweia_food_category_csv, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            category_map[row["wweia_food_category"]] = row[
                "wweia_food_category_description"
            ]

    return category_map


def select_preferred_entry(
    new: FDCIngredient, existing: FDCIngredient, allowed_datasets: list[str]
) -> FDCIngredient:
    """Given two FDCIngredient objects, return the preferred one.

    If the data_type is the same, return the newest.
    If the data_type is different, the order of preference is:
        foundation_food, sr_legacy_food, survery_fndds_food

    Parameters
    ----------
    new : FDCIngredient
        New object to check
    existing : FDCIngredient
        Existing object to check
    allowed_datasets : list[str]
        List of allowed datasets to select ingredients from

    Returns
    -------
    FDCIngredient
        Preferred object to keep
    """
    # If same data_type, return most recent
    if new.data_type == existing.data_type:
        if new.publication_date > existing.publication_date:
            return new
        else:
            return existing

    # If different data_type, return preferred
    else:
        for data_type in allowed_datasets:
            if new.data_type == data_type:
                return new
            elif existing.data_type == data_type:
                return existing

    return new


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate CSV for foundation food matching."
    )
    parser.add_argument(
        "--food",
        help="Path to food.csv exporting from Food Data Central.",
        type=str,
        required=True,
    )
    parser.add_argument(
        "--food-categories",
        help="Path to food_category.csv exporting from Food Data Central.",
        type=str,
        required=True,
    )
    parser.add_argument(
        "--wweia-food-categories",
        help="Path to wweia_food_category.csv exporting from Food Data Central.",
        type=str,
        required=True,
    )
    parser.add_argument(
        "--datasets",
        help="Datasets to include in CSV, in order of preference.",
        choices=[
            "foundation_food",
            "sr_legacy_food",
            "survey_fndds_food",
            "branded_food",
        ],
        nargs="*",
        default=["foundation_food"],
    )
    parser.add_argument(
        "--output",
        help="Path to save gzipped csv file to.",
        type=str,
        default="ingredient_parser/en/data/fdc_ingredients.csv.gz",
    )
    args = parser.parse_args()

    category_map = get_category_map(args.food_categories, args.wweia_food_categories)

    food = {}
    with open(args.food, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["data_type"] not in args.datasets:
                continue

            if (
                "Includes foods for USDA's Food Distribution Program"
                in row["description"]
            ):
                continue

            if int(row["fdc_id"]) in SKIP_FDC_IDS:
                continue

            category = category_map[row["food_category_id"]]
            # Discard whole meals or dishes
            if category in SKIP_CATEGORES or any(
                word in category.lower() for word in SKIP_CATEGORY_WORDS
            ):
                continue

            fdc = FDCIngredient(
                fdc_id=row["fdc_id"],
                data_type=row["data_type"],
                description=row["description"].replace("\xa0", " "),
                publication_date=datetime.date.fromisoformat(row["publication_date"]),
                category=category,
            )

            # If there are duplicate descriptions, only keep the preferred one
            if fdc.description in food:
                preferred = select_preferred_entry(
                    fdc, food[fdc.description], args.datasets
                )
                food[fdc.description] = preferred
            else:
                food[fdc.description] = fdc

    with gzip.open(args.output, "wt") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["fdc_id", "data_type", "description", "category"],  # type: ignore
        )
        writer.writeheader()
        for fdc in food.values():
            writer.writerow(
                {
                    "fdc_id": fdc.fdc_id,
                    "data_type": fdc.data_type,
                    "description": fdc.description,
                    "category": fdc.category,
                }
            )
        print(f"Data written to {args.output}.")
