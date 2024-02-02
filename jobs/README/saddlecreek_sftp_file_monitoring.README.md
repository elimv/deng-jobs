# saddlecreek_sftp_file_monitoring

## Description
This job is to monitor the freshness of the file delivered by saddlecreek. Saddlecreek delivers two files.
1. Inventory Snapshot: This contains the daily snapshot and is delivered daily
2. Outbound shipment Report: This report contains data about all outbound shipments. We receive the each daily if there are outbound shipments on the day.

## Expectation
1. Inventory Snapshot: We expect the file daily. If we miss the files, we notify Charu Nanda and Eric Bishop.
2. Outbound Shipment Report: This file does not have any specific cadence, ideally we have been receiving files at least 3 days a week. Hence if we go 7 days without receiving a file, a notification should be sent to Charu Nanda and Eric Bishop. 

A failure event is sent to datadog if the files are not received within the expected threshold. Datadog monitor will sent a notification to Charu and Eric.

## Contacts
- Charu Nanda (Data PM)/ charu.nanda@sonder.com

