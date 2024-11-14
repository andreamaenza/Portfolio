import pandas as pd
from IPython.display import display
from lxml import etree as ET
import requests
from datetime import date
import numpy as np
from datetime import datetime, timedelta
import pytz
from time import time, localtime, strftime
from typing import List, Generator, Any, Dict, Union, Tuple, Optional
from xml.etree.ElementTree import Element
import boto3
import hashlib
import re
import json
from botocore.exceptions import ClientError

def from_xml_to_df(filename_xml, xpath, father_attributes_path_generator_list = [], fixed_columns=[]):
    if '.xml' in filename_xml:
        tree = ET.parse(filename_xml)
        ET.indent(tree, space="\t", level=0)
        root = tree.getroot()
    else:
        root = ET.fromstring(filename_xml)
        tree = ET.ElementTree(root)
        ET.indent(tree, space="\t", level=0)
        
    data_list = []
    global match_elem
    global father_attributes
    global father_attributes_generator
    # Iterate through the 'match' elements
    for match_elem in root.findall(xpath):
        match_dict = {}
        first_attributes_modified = {}

        list_cname = []
        for cname in fixed_columns:
            ccname = cname.split('_')
            if ccname[0] == match_elem.tag:
                list_cname.append(ccname[1])
        
        first_attributes = {attr: match_elem.get(attr) for attr in list_cname}
        father_attributes_modified = {}
        ldict = {}
        if not(match_elem.text is None or match_elem.text.strip() == ''):
            first_attributes[f'{match_elem.tag}_text'] = match_elem.text
        
        father_attributes= {}
        for father_attributes_path_generator in father_attributes_path_generator_list:
            exec(f"father_attributes_generator = {father_attributes_path_generator}",globals(),ldict)
            father_attributes_generator = ldict['father_attributes_generator']
            
            if not isinstance(father_attributes_generator, dict):
                list_cname = []
                for cname in fixed_columns:
                    ccname = cname.split('_')
                    if ccname[0] == father_attributes_generator.tag:
                        list_cname.append(ccname[1])
                
                father_attributes_appo = {f'{father_attributes_generator.tag}_{attr}': father_attributes_generator.get(attr) for attr in list_cname}

                if not(father_attributes_generator.text is None or father_attributes_generator.text.strip() == ''):
                    father_attributes_modified[f'{father_attributes_generator.tag}_text'] = father_attributes_generator.text
            else:
                father_attributes_appo = father_attributes_generator

            father_attributes.update({key: value for key, value in father_attributes_appo.items() if key not in father_attributes})
        
        child_tags = [child.tag for child in match_elem]

        split_parts_list = []
        for element in fixed_columns:
            split_parts_list.append(element.split('_')[0])
        split_parts_list = list(set(split_parts_list))
        
        done_tags=[]
        for child_elem in match_elem:
            if child_elem.tag in child_tags and child_elem.tag in split_parts_list:
                if child_elem.attrib:
                    for child_attrib in child_elem.attrib:
                        if f'{child_elem.tag}_{child_attrib}' in fixed_columns:
                            key_tag = f'{child_elem.tag}_{child_attrib}'
                            if key_tag in match_dict:
                                match_dict[key_tag] = match_dict[key_tag] + [child_elem.attrib.get(f"{child_attrib}")]
                            else:
                                match_dict[key_tag] = [None]*done_tags.count(child_elem.tag)+[child_elem.attrib.get(f"{child_attrib}")]
                if not(child_elem.text is None or child_elem.text.strip() == ''):
                    if f'{child_elem.tag}_text' not in match_dict:
                        match_dict[f'{child_elem.tag}_text'] = [None]*done_tags.count(child_elem.tag)+[child_elem.text]
                    else:
                        match_dict[f'{child_elem.tag}_text'] = match_dict[f'{child_elem.tag}_text'] + [child_elem.text]
            match_dict = add_none(match_dict)
            done_tags.append(child_elem.tag)
        
        for key, value in father_attributes.items():
            if not match_dict:
                father_attributes_modified[key] = [value]
            else:
                father_attributes_modified[key] = [value] * len(match_dict[next(iter(match_dict))])
        
        for key, value in first_attributes.items():
            if not match_dict:
                first_attributes_modified[f"{match_elem.tag}_{key}"] = [value]
            else:
                first_attributes_modified[f"{match_elem.tag}_{key}"] = [value] * len(match_dict[next(iter(match_dict))])

        match_dict_final = {**match_dict, **first_attributes_modified, **father_attributes_modified}
        
        data_list.append(match_dict_final)

    general_df = pd.DataFrame()

    for i in data_list:    
        df = pd.DataFrame(i)
        df = df.explode(list(df.columns)).reset_index(drop=True)
        general_df = pd.concat([general_df, df])

    general_df = general_df.reset_index(drop=True).drop_duplicates()

    if fixed_columns:
        general_df = add_nan_columns(general_df, fixed_columns)

    return general_df