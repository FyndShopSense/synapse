import asyncio
from typing import Any, List, Dict
import asyncpg

from synapse.ai_genetic.connectors.sql.base_connector import BaseConnector


class PostgresConnector(BaseConnector):
    """A connector class for interacting with PostgreSQL databases."""

    def __init__(self, credentials: dict, **kwargs):
        """Initialize the PostgreSQL connector.

        Args:
            credentials (dict): A dictionary containing PostgreSQL connection details:
                - host: The database host
                - port: The database port
                - database: The database name
                - user: The database user
                - password: The database password
            **kwargs: Additional connection parameters to pass to asyncpg.create_pool
        """
        super().__init__(credentials=credentials)
        self.host = credentials.get("host")
        self.port = credentials.get("port")
        self.database = credentials.get("database")
        self.user = credentials.get("user")
        self.password = credentials.get("password")
        self.kwargs = kwargs
        self.pool = None

    async def connect(self):
        """Establish connection to the PostgreSQL database."""
        try:
            self.pool = await asyncpg.create_pool(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                **self.kwargs
            )
        except Exception as e:
            raise Exception(f"Failed to connect to PostgreSQL: {str(e)}")

    async def verify_credentials(self) -> bool:
        """Verify if the provided credentials are valid.

        Returns:
            bool: True if credentials are valid, False otherwise.
        """
        try:
            async with self.pool.acquire() as conn:
                await conn.execute('SELECT 1')
            return True
        except Exception:
            return False

    async def execute_query(self, query: str, params: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Execute a query on the PostgreSQL database.

        Args:
            query (str): The SQL query to execute.
            params (Dict[str, Any], optional): Parameters for the query.

        Returns:
            List[Dict[str, Any]]: Query results as a list of dictionaries.

        Raises:
            Exception: If there is an error executing the query.
        """
        try:
            async with self.pool.acquire() as conn:
                if params:
                    rows = await conn.fetch(query, **params)
                else:
                    rows = await conn.fetch(query)
                return [dict(row) for row in rows]
        except Exception as e:
            raise Exception(f"Error executing query: {str(e)}")

    async def list_tables(self) -> List[str]:
        """List all tables in the database.

        Returns:
            List[str]: A list of table names in the database.

        Raises:
            Exception: If there is an error fetching the tables.
        """
        try:
            query = """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """
            return await self.execute_query(query)
        except Exception as e:
            raise Exception(f"Error listing tables: {str(e)}")

    async def describe_table(self, table_name: str) -> Dict[str, Any]:
        """Get schema information for a specific table.

        Args:
            table_name (str): The name of the table to describe.

        Returns:
            Dict[str, Any]: A dictionary containing table schema information including:
                - columns: List of column information (name, type, nullable, etc.)
                - primary_keys: List of primary key columns
                - foreign_keys: List of foreign key relationships

        Raises:
            Exception: If there is an error fetching the table description.
        """
        try:
            # Get column information
            columns_query = """
                SELECT 
                    column_name,
                    data_type,
                    is_nullable,
                    column_default,
                    character_maximum_length
                FROM information_schema.columns
                WHERE table_schema = 'public'
                AND table_name = $1
                ORDER BY ordinal_position;
            """
            columns = await self.execute_query(columns_query, {'$1': table_name})

            # Get primary key information
            pk_query = """
                SELECT kcu.column_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                    ON tc.constraint_name = kcu.constraint_name
                WHERE tc.constraint_type = 'PRIMARY KEY'
                AND tc.table_schema = 'public'
                AND tc.table_name = $1;
            """
            primary_keys = await self.execute_query(pk_query, {'$1': table_name})

            # Get foreign key information
            fk_query = """
                SELECT
                    kcu.column_name,
                    ccu.table_name AS foreign_table_name,
                    ccu.column_name AS foreign_column_name
                FROM information_schema.table_constraints AS tc
                JOIN information_schema.key_column_usage AS kcu
                    ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage AS ccu
                    ON ccu.constraint_name = tc.constraint_name
                WHERE tc.constraint_type = 'FOREIGN KEY'
                AND tc.table_schema = 'public'
                AND tc.table_name = $1;
            """
            foreign_keys = await self.execute_query(fk_query, {'$1': table_name})

            return {
                'columns': columns,
                'primary_keys': [pk['column_name'] for pk in primary_keys],
                'foreign_keys': foreign_keys
            }
        except Exception as e:
            raise Exception(f"Error describing table {table_name}: {str(e)}")

    async def close(self):
        """Close the connection pool."""
        if self.pool:
            await self.pool.close()
            self.pool = None
