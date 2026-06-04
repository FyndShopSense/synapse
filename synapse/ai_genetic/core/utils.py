import re
import tiktoken
from datetime import datetime


def add_timestamp_to_filename(file_name: str) -> str:
    """
    Add timestamp to filename to ensure uniqueness.
    
    Args:
        file_name (str): Original filename with or without extension
        
    Returns:
        str: Filename with timestamp added before the extension
        
    Examples:
        "report.csv" -> "report_20241201_143052.csv"
        "data_export.csv" -> "data_export_20241201_143052.csv"
        "file_without_ext" -> "file_without_ext_20241201_143052"
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name_parts = file_name.rsplit('.', 1)  # Split filename and extension
    if len(name_parts) == 2:
        return f"{name_parts[0]}_{timestamp}.{name_parts[1]}"
    else:
        return f"{file_name}_{timestamp}"


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    """
    Count the number of tokens in a text string using tiktoken.
    
    Args:
        text (str): The text to count tokens for
        model (str): The model to use for token counting (default: gpt-4o-mini)
        
    Returns:
        int: Number of tokens in the text
    """
    try:
        encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except KeyError:
        # Fallback to cl100k_base encoding if model not found
        encoding = tiktoken.get_encoding("cl100k_base")
        return len(encoding.encode(text))


def has_limit_clause(query: str) -> bool:
    """
    Check if a SQL query already contains a LIMIT clause.

    Args:
        query (str): SQL query to check

    Returns:
        bool: True if query contains LIMIT clause, False otherwise
    """
    cleaned_query = re.sub(r'--.*$', '', query, flags=re.MULTILINE)
    cleaned_query = re.sub(r'/\*.*?\*/', '', cleaned_query, flags=re.DOTALL)
    cleaned_query = ' '.join(cleaned_query.split())

    return bool(re.search(r'\bLIMIT\s+\d+\b', cleaned_query, re.IGNORECASE))


def add_limit_to_query(query: str, max_results: int) -> str:
    """
    Add a LIMIT clause to a SQL query if it doesn't already have one.

    Args:
        query (str): Original SQL query
        max_results (int): Maximum number of results to return

    Returns:
        str: Modified query with LIMIT clause added if needed
    """
    if not max_results or max_results <= 0:
        return query

    if has_limit_clause(query):
        return query

    # Remove trailing semicolon and whitespace
    modified_query = query.rstrip().rstrip(';')

    # Add LIMIT clause
    modified_query += f" LIMIT {max_results}"

    return modified_query


def convert_select_to_count(query: str) -> str:
    """
    Convert a SELECT query to a COUNT query to get the total number of rows.
    
    Args:
        query (str): Original SELECT query
        
    Returns:
        str: COUNT query that returns the total number of rows
        
    Examples:
        "SELECT * FROM table" -> "SELECT COUNT(*) as total_count FROM table"
        "SELECT col1, col2 FROM table WHERE x=1" -> "SELECT COUNT(*) as total_count FROM table WHERE x=1"
    """
    # Remove trailing semicolon and whitespace
    cleaned_query = query.rstrip().rstrip(';').strip()
    
    # Remove comments
    cleaned_query = re.sub(r'--.*$', '', cleaned_query, flags=re.MULTILINE)
    cleaned_query = re.sub(r'/\*.*?\*/', '', cleaned_query, flags=re.DOTALL)
    
    # Remove any existing LIMIT and OFFSET clauses for count query
    cleaned_query = re.sub(r'\s+LIMIT\s+\d+', '', cleaned_query, flags=re.IGNORECASE)
    cleaned_query = re.sub(r'\s+OFFSET\s+\d+', '', cleaned_query, flags=re.IGNORECASE)
    
    # Remove ORDER BY clause as it's not needed for counting
    cleaned_query = re.sub(r'\s+ORDER\s+BY\s+[^)]+(?=\s*$)', '', cleaned_query, flags=re.IGNORECASE)
    
    # Wrap the query in a COUNT subquery
    count_query = f"SELECT COUNT(*) as total_count FROM ({cleaned_query}) as count_subquery"
    
    return count_query


def add_limit_offset_to_query(query: str, limit: int, offset: int) -> str:
    """
    Add LIMIT and OFFSET clauses to a SQL query for pagination.
    
    Args:
        query (str): Original SQL query
        limit (int): Number of rows to return
        offset (int): Number of rows to skip
        
    Returns:
        str: Modified query with LIMIT and OFFSET clauses
    """
    # Remove trailing semicolon and whitespace
    modified_query = query.rstrip().rstrip(';').strip()
    
    # Remove any existing LIMIT and OFFSET clauses
    modified_query = re.sub(r'\s+LIMIT\s+\d+', '', modified_query, flags=re.IGNORECASE)
    modified_query = re.sub(r'\s+OFFSET\s+\d+', '', modified_query, flags=re.IGNORECASE)
    
    # Add LIMIT and OFFSET
    modified_query += f" LIMIT {limit} OFFSET {offset}"
    
    return modified_query