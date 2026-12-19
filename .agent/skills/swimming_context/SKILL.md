
# Swimming Domain Context
---
description: Terms, rules, and mappings for competitive swimming (strokes, distances, courses)
---

## Overview

This skill provides the domain knowledge required to correctly parse, validate, and normalize swimming competition data. It is based on standard international and USMS rules, adapted for the Taiwanese context (English/Chinese mappings).

## Terminology

### General Terms

| Preferred Term | Chinese | Alternatives (Avoid)      | Notes                                                                 |
| :---           | :---    | :---                      | :---                                                                  |
| **Meet**       | 比賽/賽事 | Competition, Tournament   | "Meet" is the standard term for a swimming competition event.         |
| Event Name     | 項目     | Event, Race               | Description of the race (e.g., "50m Free").                           |
| Event Number   | 項次     | Event #                   | Sequential number of the event in the meet order.                     |
| Heat           | 組別     | Round                     | Specific group of swimmers racing simultaneously in an event.         |
| Lane           | 水道     |                           | The specific lane assigned to a swimmer in a heat.                    |
| **Split**      | 分段成績 | Lap time                  | Time recorded for specific portion of a race (e.g., first 50m of 100m).|
| **Leg**        | 棒次     | Relay Leg                 | A portion of a relay event swum by a single team member.              |
| **Heat Sheet** | 秩序冊   | Program                   | The schedule of events, heats, and lane assignments.                  |
| **Seed Time**  | 報名成績 | Entry Time                | The prior best time submitted for seeding in a meet.                  |

### Strokes (泳姿)

| English      | Chinese | Abbrev (EN) | Notes                               |
| :---         | :---    | :---        | :---                                |
| Freestyle    | 自由式   | Free        | Typically means front crawl         |
| Backstroke   | 仰式     | Back        |                                     |
| Breaststroke | 蛙式     | Breast      |                                     |
| Butterfly    | 蝶式     | Fly         |                                     |
| Medley       | 混合式   | IM (Indiv)  |                                     |

### Courses (水道長度/池種類)

| Code | English             | Chinese       | Length | Notes                                    |
| :--- | :---                | :---          | :---   | :---                                     |
| LCM  | Long Course Meters  | 長水道 (50m)   | 50m    | Olympic standard                         |
| SCM  | Short Course Meters | 短水道 (25m)   | 25m    | Common in winter/local meets             |
| SCY  | Short Course Yards  | 短水道 (25y)   | 25y    | US-specific (USMS/NCAA), rare in Taiwan  |

### Event Type (賽制)

Also referred to as **Stage**, **Phase** or **Round** of competition.

| English             | Chinese    | Description                                             |
| :---                | :---       | :---                                                    |
| Prelims/Heats       | 預賽       | Qualifying round to determine finalists                 |
| Finals              | 決賽       | Championship round for medals                           |
| Timed Finals        | 計時決賽    | Swum once, ranked by time across all heats (no finals)  |
| Semi-Finals         | 準決賽     | Round between prelims and finals (Olympics/High-level)  |

### Relays (接力)

| English             | Chinese            | Composition                                   |
| :---                | :---               | :---                                          |
| Freestyle Relay     | 自由式接力          | 4 swimmers x Freestyle                        |
| Medley Relay        | 混合式接力          | 4 swimmers x (Back -> Breast -> Fly -> Free)  |
| Mixed Relay         | 男女混合接力        | 2 Men + 2 Women                               |

> **Note on Medley Order**:
> - **Individual Medley (IM)**: Fly -> Back -> Breast -> Free
> - **Medley Relay**: Back -> Breast -> Fly -> Free (Backstroke starts in water)

### Standard Distances

#### Individual
- **Freestyle**: 50, 100, 200, 400 (LCM/SCM), 500 (SCY), 800 (LCM/SCM), 1000 (SCY), 1500 (LCM/SCM), 1650 (SCY)
- **Back/Breast/Fly**: 50, 100, 200
- **IM**: 100 (SCM/SCY only), 200, 400

#### Relays
- 200 (4x50)
- 400 (4x100)
- 800 (4x200) - Usually Freestyle only

### Records & Abbreviations (紀錄與縮寫)

| Abbreviation     | Meaning                       | Scope / Notes                                                                 |
| :---             | :---                          | :---                                                                          |
| **WR**           | World Record                  | All-time best performance on Earth.                                           |
| **OR**           | Olympic Record                | Best ever performance during the Olympic Games.                               |
| **MR**           | Meet Record                   | Best ever performance at a specific competition.                              |
| **CR**           | Championship Record           | Best time in the history of a specific Championship.                          |
| **AR**           | Area/Continental Record       | Best time within a specific region (e.g., Europe, Americas).                  |
| **NR**           | National Record               | Best time ever achieved by an athlete from that country.                      |
| **WJR / WU20R**  | World Junior Record           | Best time by an athlete under 20 years of age.                                |
| **PR / PB**      | Personal Record / Best        | The fastest time a swimmer has ever officially recorded in an event.          |

### Qualifying Standards & "Cuts" (參賽標準)

- **Olympic Games Standards**:
  - **OQT** (Olympic Qualifying Time): Also known as the "A" cut. Achieving it at an approved event guarantees automatic qualification.
  - **OCT** (Olympic Consideration Time): Also known as the "B" cut or OST (Olympic Selection Time). Invited only if the quota hasn't been filled by "A" cut swimmers.
  - **Universality Places**: "Wildcards" allowing countries with no qualifying swimmers to enter one male and one female athlete.
- **World & National Championship Standards**:
  - **"A" and "B" Standards**: World Championships use World Aquatics "A" and "B" times. National teams typically only select "B" cut swimmers if no one hit the "A" cut.
  - **Motivational Time Standards**: Used in US age-group swimming.
    - **AAAA**: Top 2% of the age group.
    - **AAA**: Top 6%.
    - **AA**: Top 8%.
    - **A / BB / B**: Lower tiers used to qualify for Regional or State-level meets.

## Parsing Rules & Logic

1.  **Event Normalization**:
    -   Always normalize event names to `{Distance}{Unit}{Stroke}` format in Chinese if possible (e.g., "50公尺自由式").
    -   If suffix exists ("-預賽"), extract it to `賽制` column.
    -   "800公尺" and "1500公尺" implicitly mean Freestyle unless specified otherwise.

2.  **Time Formatting**:
    -   Standard: `HH:MM:SS.ss` (pad hours/minutes if missing).

3.  **Disqualification (DQ)**:
    -   Often noted as `DQ`, `犯規`, or specific codes. These should be preserved in `備註` or a status column, and `比賽成績` may be empty or explicitly marked.
