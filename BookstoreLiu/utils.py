import re
from typing import Dict, Optional
import logging

def extract_email(text: str) -> Optional[str]:
    """Extract email address from text"""
    try:
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        match = re.search(email_pattern, text)
        return match.group() if match else None
    except Exception as e:
        logging.error(f"Error extracting email: {e}")
        return None

def extract_phone(text: str) -> Optional[str]:
    """Extract phone number from text"""
    try:
        # Pattern for various phone number formats
        phone_patterns = [
            r'\b\d{3}-\d{3}-\d{4}\b',  # 123-456-7890
            r'\b\(\d{3}\)\s*\d{3}-\d{4}\b',  # (123) 456-7890
            r'\b\d{3}\s*\d{3}\s*\d{4}\b',  # 123 456 7890
            r'\b\d{10}\b',  # 1234567890
            r'\+\d{1,3}\s*\d{3}\s*\d{3}\s*\d{4}\b',  # +1 123 456 7890
        ]
        
        for pattern in phone_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group().strip()
        
        return None
    except Exception as e:
        logging.error(f"Error extracting phone: {e}")
        return None

def parse_address(text: str) -> Dict[str, Optional[str]]:
    """Parse address components from text"""
    try:
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        result = {
            'address_line1': None,
            'address_line2': None,
            'city': None,
            'state': None,
            'postal_code': None,
            'country': None
        }
        
        if not lines:
            return result
        
        # First line is usually street address
        if len(lines) >= 1:
            result['address_line1'] = lines[0]
        
        # Look for postal code pattern in the last line
        if len(lines) >= 2:
            last_line = lines[-1]
            
            # Check if last line looks like "City, State ZIP" or "City State ZIP"
            city_state_zip_pattern = r'^(.+?)[,\s]+([A-Z]{2})\s+(\d{5}(?:-\d{4})?)$'
            match = re.match(city_state_zip_pattern, last_line)
            
            if match:
                result['city'] = match.group(1).strip()
                result['state'] = match.group(2).strip()
                result['postal_code'] = match.group(3).strip()
                
                # If there are 3 or more lines, the middle one(s) might be address_line2
                if len(lines) >= 3:
                    result['address_line2'] = lines[1]
            else:
                # If we can't parse city/state/zip, treat remaining lines as address_line2
                if len(lines) >= 2:
                    result['address_line2'] = '\n'.join(lines[1:])
        
        # Look for country in any line
        common_countries = ['USA', 'US', 'United States', 'Canada', 'UK', 'United Kingdom']
        for line in lines:
            for country in common_countries:
                if country.lower() in line.lower():
                    result['country'] = country
                    break
        
        # Default country
        if not result['country']:
            result['country'] = 'USA'
        
        return result
    except Exception as e:
        logging.error(f"Error parsing address: {e}")
        return {
            'address_line1': None,
            'address_line2': None,
            'city': None,
            'state': None,
            'postal_code': None,
            'country': 'USA'
        }

def clean_sku(sku: str) -> str:
    """Clean and standardize SKU format"""
    if not sku:
        return ''
    
    # Remove special characters and convert to uppercase
    cleaned = re.sub(r'[^A-Z0-9-]', '', sku.upper())
    return cleaned

def format_currency(amount) -> str:
    """Format currency amount for display"""
    try:
        return f"${float(amount):,.2f}"
    except (ValueError, TypeError):
        return "$0.00"

def format_phone(phone: str) -> str:
    """Format phone number for display"""
    if not phone:
        return ''
    
    # Remove all non-digit characters
    digits = re.sub(r'\D', '', phone)
    
    # Format based on length
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    elif len(digits) == 11 and digits[0] == '1':
        return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    else:
        return phone  # Return original if can't format

def truncate_text(text: str, max_length: int = 50) -> str:
    """Truncate text with ellipsis if too long"""
    if not text:
        return ''
    
    if len(text) <= max_length:
        return text
    
    return text[:max_length-3] + '...'

def validate_email(email: str) -> bool:
    """Validate email address format"""
    if not email:
        return False
    
    pattern = r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}$'
    return bool(re.match(pattern, email))

def generate_tracking_number() -> str:
    """Generate a tracking number"""
    import random
    import string
    
    # Generate tracking number in format: TRK + 2 letters + 8 digits
    letters = ''.join(random.choices(string.ascii_uppercase, k=2))
    numbers = ''.join(random.choices(string.digits, k=8))
    
    return f"TRK{letters}{numbers}"

def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe file operations"""
    # Remove path separators and other dangerous characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Remove any leading/trailing whitespace and dots
    sanitized = sanitized.strip(' .')
    return sanitized or 'unnamed_file'
