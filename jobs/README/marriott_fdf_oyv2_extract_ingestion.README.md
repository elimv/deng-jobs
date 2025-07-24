## Report Content

### Report Description
The OYv2 Extract provides the latest picture of Demand & Hurdle Revenue Data Extract Revenue and Room Collection data. This feed contains data from one yield. It includes on the book, demand and hurdle data at the day level.

### Key Information

| Attribute | Value |
|-----------|-------|
| **File Name** | `OYv2_Extract_YYYYMMDD.csv` |
| **Frequency** | Every other day (except Monday) |
| **Schedule** | The report is generated every Wednesday, Friday, and Sunday, each time processing and loading data for the previous closed day (i.e., Wednesday's report covers Tuesday, Friday's covers Thursday, and Sunday's covers Saturday). This ensures the report always contains complete data for a fully closed business day. |
| **Target Database** | `BLUESKY` |
| **Target Schema** | `MARRIOTT_FDF` |
| **Target Table** | `oyv2_extract` |
| **Contact** | datafeed.support@marriott.com |
| **Column renaming** | This job includes column renaming |

### File Layout
- **Header**: Contains column headers matching the data dictionary
- **Column Delimiter**: Comma (,)
- **Values**: Each column and value is enclosed with double quotes ("")
- **Null Handling**: Empty space for null values
- **Line Character**: \n (UNIX representation)

### Important Notes
- Extract files will be delivered on daily basis by 8:00 AM EST
- Extract files will be delivered based on the extract date for the data, typically T-1 date
- Extract files will be extracted per owner basis against files received from source per franchise basis
- Each extract files having data from multiple franchises will have header calculated as Max room collection for that owner among all properties, properties having few room collections will see null columns in case data for room collection is not available beyond the room collection number value

## Processing Issues
In case on any day the data is not received or processed for the Demand & Hurdle Revenue Data Extract, it will be caught up in the next run.
