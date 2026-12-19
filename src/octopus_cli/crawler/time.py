import re
import pandas as pd

def convert_time_format(time_str):
    """
    Converts a time string to the format "HH:MM:SS.ss".

    Args:
        time (str): A string containing the time information.

    Returns:
        str: The time in the format "HH:MM:SS.ss".
    """

    if time_str is None or time_str == "":
        return time_str

    re_time = re.match(r"([:\d]+\.[\d]+)", time_str)
    time_str = re_time.group(1)

    # time if time format of 3:08.77 or 08.77. Convert to 00:03:08.77
    if ":" in time_str:
        parts = time_str.split(":")
        if len(parts) == 2:
            minutes, seconds = parts
            time_str = f"00:{minutes.zfill(2)}:{seconds}"
        elif len(parts) == 3:
            hours, minutes, seconds = parts
            time_str = f"{hours.zfill(2)}:{minutes.zfill(2)}:{seconds}"
    else:
        time_str = f"00:00:{time_str}"

    return time_str

def convert_time_string(time_str):
    """
    Converts a time string into a standardized format.

    This function takes a time string in either "MM:SS.sss" or "SS.sss" format and converts it to "HH:MM:SS.sss" format.
    If the input time string does not match the expected formats or is NaN, it returns the original time string.
    """

    if pd.isna(time_str):
        time_str = ''
    elif not isinstance(time_str, str):
        time_str = str(time_str)
    
    time_str = time_str.strip()

    try:
        if re_time := re.match(r"^\d{1,2}:\d{2}\.\d{1,3}$", time_str):
            # Standard MM:SS.ss format
            time_str = re_time.group(0)
            try:
                return pd.to_datetime(time_str, format='%M:%S.%f').strftime('%H:%M:%S.%f')[:-4]
            except ValueError:
                # Fallback for overflow seconds (e.g. 06:65.17)
                parts = time_str.split(':')
                minutes = int(parts[0])
                seconds_parts = parts[1].split('.')
                seconds = int(seconds_parts[0])
                fraction = int(seconds_parts[1]) if len(seconds_parts) > 1 else 0
                
                # Normalize
                total_seconds = minutes * 60 + seconds
                hours = total_seconds // 3600
                total_seconds %= 3600
                minutes = total_seconds // 60
                seconds = total_seconds % 60
                
                # Reconstruct
                # Assuming fraction is .00 (2 digits) or .000 (3 digits)
                # Original regex checks \d{1,3} for fraction
                return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{fraction:02d}"

        elif re_time := re.match(r"^\d{1,2}\.\d{1,2}$", time_str):
            time_str = re_time.group(0)
            return pd.to_datetime(time_str, format='%S.%f').strftime('%H:%M:%S.%f')[:-4]
            
        elif match := re.match(r"^(\d+)分(\d+)秒(\d+)$", time_str):
            # Format: '1分10秒50' -> '00:01:10.50'
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            centiseconds = int(match.group(3))
            
            # Normalize
            total_seconds = minutes * 60 + seconds
            hours = total_seconds // 3600
            total_seconds %= 3600
            minutes = total_seconds // 60
            seconds = total_seconds % 60
            
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"
            
        elif match := re.match(r"^(\d+)秒(\d+)$", time_str):
            # Format: '52秒00' -> '00:00:52.00'
            seconds = int(match.group(1))
            centiseconds = int(match.group(2))
            
            total_seconds = seconds
            hours = total_seconds // 3600
            total_seconds %= 3600
            minutes = total_seconds // 60
            seconds = total_seconds % 60

            return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"

    except ValueError as e:
        print(f"ValueError: {e}. Time string: {time_str}")
    return time_str

def df_standardize_time_record(df, column_name="record"):
    """
    Converts the 'record' column in the given DataFrame by applying the convert_time_string function to each entry.
    """
    df[column_name] = df[column_name].apply(convert_time_string)
    return df

def convert_to_minutes_format(time_str):
    """
    Convert time from "HH:MM:SS.ss" to "MM:SS.ss" format.

    Args:
        time_str (str): Time in format like "00:03:08.77"

    Returns:
        str: Time in format like "3:08.77" or original string if no conversion needed
    """
    if pd.isna(time_str) or time_str == '---' or not isinstance(time_str, str):
        return time_str

    # Match HH:MM:SS.ss format
    match = re.match(r'^(\d{2}):(\d{2}):(\d{2})\.(\d{2})$', time_str)
    if match:
        hours, minutes, seconds, centiseconds = match.groups()
        return f"{minutes}:{seconds}.{centiseconds}"

    return time_str

def ad_to_roc_year(ad_year: int) -> int:
    """
    Convert AD year to Republic of China (ROC) year.
    Formula: ROC = AD - 1911
    
    Args:
        ad_year: The AD year (e.g. 2026)
        
    Returns:
        int: The ROC year (e.g. 115)
    """
    return ad_year - 1911

def roc_to_ad_year(roc_year: int) -> int:
    """
    Convert Republic of China (ROC) year to AD year.
    Formula: AD = ROC + 1911
    
    Args:
        roc_year: The ROC year (e.g. 115)
        
    Returns:
        int: The AD year (e.g. 2026)
    """
    return roc_year + 1911

def get_current_roc_year() -> int:
    """
    Get the current Republic of China (ROC) year.
    
    Returns:
        int: The current ROC year.
    """
    from datetime import datetime
    return ad_to_roc_year(datetime.now().year)