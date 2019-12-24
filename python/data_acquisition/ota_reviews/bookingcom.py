#!/usr/local/bin/python3
import os
import csv
import time
import json
import boto3
import pandas as pd
import pickle
import logging
import requests
import datetime
import argparse
import xml.etree.ElementTree as ET
from botocore.exceptions import ClientError

# logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
file_handler = logging.FileHandler('bcom_reviews.log')
stream_handler = logging.StreamHandler()
file_handler.setLevel(logging.DEBUG)
stream_handler.setLevel(logging.ERROR)
logger.addHandler(file_handler)
logger.addHandler(stream_handler)
current_timestamp = time.strftime("%Y-%m-%d:%H:%M:%S")

parser = argparse.ArgumentParser(
    description='Acquire booking.com review data and print it to a CSV file.')
parser.add_argument(
    '-d',
    '--start-date',
    action='store',
    dest='start_date',
    help='Date from which to begin collecting data (MM/DD/YYYY)')
parser.add_argument(
    '--simple',
    action='store_true',
    help=
    'Simple output - Show only a few fields (propertyID, timestamps, review score)'
)
parser.add_argument('-o',
                    '--output-file',
                    action='store',
                    dest='output_file',
                    default='bookingcom_reviews' + str(current_timestamp) +
                    '.csv',
                    help='Name of the file to write the output to.')
parser.add_argument(
    '-s',
    '--score',
    action='store_true',
    help='Fetch property score statistics instead of review data.')
parser.add_argument('-t',
                    '--test',
                    action='store_true',
                    help='Test run. Only query the first 5 properties')

BOOKINGCOM_AUTH_USER_NAME = "flatbook-otautomate"
BOOKINGCOM_AUTH_PASSWORD = os.getenv('BOOKINGCOM_AUTH_PASSWORD')
print(BOOKINGCOM_AUTH_PASSWORD)

PROXY = {
    'https':
    'http://' + os.getenv('BOOKINGCOM_PROXY_USER') + ':' +
    os.getenv('BOOKINGCOM_PROXY_PASSWORD') + '@54.91.182.132:55577',
    'http':
    'http://' + os.getenv('BOOKINGCOM_PROXY_USER') + ':' +
    os.getenv('BOOKINGCOM_PROXY_PASSWORD') + '@54.91.182.132:55577'
}
print(PROXY)

# it's bad to have global variables, but it is a quick solution
global_headers = []
pickle_file_name = ".bookingcom_api_data.pkl"

# start date defaults to last week
from_date = datetime.date.today() - datetime.timedelta(weeks=1)


class Property:
    property_id = None
    status = None
    name = None

    def __init__(self, xml_data):
        logger.debug(xml_data)
        self.property_id = xml_data.attrib['HotelCode']
        self.status = xml_data[0].attrib['HotelStatus']
        self.name = xml_data.attrib['HotelName']

    def __str__(self):
        return "{0} | {1}".format(self.property_id, self.name)


def printProgressBar(iteration,
                     total,
                     prefix='',
                     suffix='',
                     decimals=1,
                     length=50,
                     fill='█',
                     printEnd="\r"):
    """
    Call in a loop to create terminal progress bar
    @params:
        iteration   - Required  : current iteration (Int)
        total       - Required  : total iterations (Int)
        prefix      - Optional  : prefix string (Str)
        suffix      - Optional  : suffix string (Str)
        decimals    - Optional  : positive number of decimals in percent complete (Int)
        length      - Optional  : character length of bar (Int)
        fill        - Optional  : bar fill character (Str)
        printEnd    - Optional  : end character (e.g. "\r", "\r\n") (Str)
    """
    percent = ("{0:." + str(decimals) + "f}").format(
        100 * (iteration / float(total)))
    filledLength = int(length * iteration // total)
    bar = fill * filledLength + '-' * (length - filledLength)
    print('\r%s |%s| %s%% %s' % (prefix, bar, percent, suffix), end=printEnd)
    # Print New Line on Complete
    if iteration == total:
        print()


def parse_date(date_str):
    logger.debug('Parsing date')
    errors = False
    values = date_str.split("/")
    try:
        if int(values[2]) < 100:
            raise ValueError
        return_value = datetime.datetime(int(values[2]), int(values[0]),
                                         int(values[1]))
    except:
        errors = True
    if errors:
        raise ValueError('Start date must be in the format MM/DD/YYYY.')
    logger.debug('Date: {}'.format(return_value))
    return return_value


# get list of properties
def get_property_list():
    logger.info('Retrieving list of properties')
    uri = "https://supply-xml.booking.com/hotels/ota/OTA_HotelSearch"
    authorization = requests.auth.HTTPBasicAuth(BOOKINGCOM_AUTH_USER_NAME,
                                                BOOKINGCOM_AUTH_PASSWORD)

    try:
        request_body = '<OTA_HotelSearchRQ xmlns="http://www.opentravel.org/OTA/2003/05" Version="2.001"></OTA_HotelSearchRQ>'
        response = requests.post(uri,
                                 auth=authorization,
                                 proxies=PROXY,
                                 data=request_body)
    except:
        logger.critical(
            "Failed to gather list of properties from Booking.com. Check network connectivity and retry."
        )
        raise SystemExit
    property_list = []

    root = ET.fromstring(response.text)
    properties = root[0]
    for p in properties:
        logger.debug(p)
        property = Property(p)
        if property.status == "Open / bookable":
            property_list.append(property)
    return property_list


# extract header data and save individual json files
def fetch_data(property):
    logger.debug("Processing property {}".format(property))
    global global_headers

    if args.score:
        next_page = "https://supply-xml.booking.com/review-api/properties/{0}/score".format(
            property.property_id)
    else:
        next_page = "https://supply-xml.booking.com/review-api/properties/{0}/reviews?from_date={1}".format(
            property.property_id, from_date.strftime("%Y-%m-%d"))
    fp = open(pickle_file_name, 'ab+')
    while (next_page):
        authorization = requests.auth.HTTPBasicAuth(BOOKINGCOM_AUTH_USER_NAME,
                                                    BOOKINGCOM_AUTH_PASSWORD)
        logger.debug("Calling {}".format(next_page))
        try:
            response = requests.get(next_page,
                                    auth=authorization,
                                    proxies=PROXY)
            print(PROXY)
            print(BOOKINGCOM_AUTH_PASSWORD)
            print(BOOKINGCOM_AUTH_USER_NAME)
            response_data = response.json()
        except:
            logger.error(
                "Error connecting to Booking.com. Property {} data not retrieved."
                .format(property.property_id))
            break

        logger.debug(response_data)
        try:
            next_page = response_data['meta']['next_page']
        except KeyError:
            next_page = False  # There is no next page
            #break
        logger.debug("Reponse data: {}".format(response_data))

        if not args.score:
            response_data = response_data['data']['reviews']
            for entry in response_data:
                data = flatten_dictionary(entry)
                global_headers = list(set(global_headers) | set(data.keys()))
                data['property_id'] = property.property_id
                data['property_name'] = property.name
                pickle.dump(data, fp)
        else:
            response_data = response_data['data']['scores']
            data = flatten_dictionary(response_data)
            global_headers = list(set(global_headers) | set(data.keys()))
            data['property_id'] = property.property_id
            data['property_name'] = property.name
            pickle.dump(data, fp)

    fp.close()


def get_keys(dictionary):
    key_list = []
    for key in dictionary.keys():
        if isinstance(dictionary[key], dict):
            nested_keys = get_keys(dictionary[key])
            for nkey in nested_keys:
                full_nkey = key + "/" + nkey
                key_list.append(full_nkey)
        else:
            key_list.append(key)
    return key_list


def flatten_dictionary(dictionary):
    output = {}
    for key in dictionary.keys():
        if isinstance(dictionary[key], dict):
            nested_data = flatten_dictionary(dictionary[key])
            for nkey in nested_data.keys():
                full_nkey = key + "/" + nkey
                output[full_nkey] = nested_data[nkey]
        else:
            output[key] = dictionary[key]
    return output


# parse the data and output it to a csv file
def print_data(format="csv"):
    # parse and save data
    in_file = open(pickle_file_name, "rb")
    out_file = open(args.output_file, "w")
    if args.simple and not args.score:
        writer = csv.DictWriter(out_file,
                                columns=[
                                    'property_id', 'created_timestamp',
                                    'last_change_timestamp',
                                    'scoring/review_score'
                                ])
    else:
        global_headers.sort()
        global_headers.insert(0, 'property_id')
        global_headers.insert(1, 'property_name')
        logging.debug('Field names: {}'.format(global_headers))
        writer = csv.DictWriter(out_file, fieldnames=global_headers)
    writer.writeheader()
    while True:
        try:
            record = pickle.load(in_file)
            writer.writerow(record)
        except EOFError:
            break
    in_file.close()
    out_file.close()

    writer = str(writer)

    return writer


def upload_file(file_name, bucket, object_name=None):
    """Upload a file to an S3 bucket

    :param file_name: File to upload
    :param bucket: Bucket to upload to
    :param object_name: S3 object name. If not specified then file_name is used
    :return: True if file was uploaded, else False
    """

    # If S3 object_name was not specified, use file_name
    if object_name is None:
        object_name = file_name

    # Upload the file
    s3_client = boto3.client('s3')
    try:
        response = s3_client.upload_file(file_name, bucket, object_name)
    except ClientError as e:
        logging.error(e)
        return False
    return True


if __name__ == "__main__":

    bucket_name = 'bookingcom-data'

    args = parser.parse_args()
    if args.start_date:
        from_date = parse_date(args.start_date)

    open(pickle_file_name,
         'w').close()  # make sure this file is empty before beginning
    count = 0  # Only tells the user how far along the process is.
    properties = get_property_list()
    printProgressBar(count,
                     len(properties),
                     prefix="Progress",
                     suffix="Complete")

    for property in properties:
        # extract header data while downloading individual property data
        if args.test and count >= 5:
            break
        fetch_data(property)
        # format all downloaded data
        count += 1
        printProgressBar(count,
                         len(properties),
                         prefix="Progress",
                         suffix="Complete")

    print()  # advance to the line after the progress bar

    upload_file('bookingcom_reviews' + str(current_timestamp) + '.csv',
                bucket_name, print_data())

    print("Data pull complete. Output written to {}.".format(args.output_file))
