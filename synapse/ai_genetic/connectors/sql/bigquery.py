import asyncio
import re
from typing import Any, List, Dict

import google.auth.exceptions
from google.cloud import bigquery
from google.oauth2 import service_account

from synapse.ai_genetic.connectors.sql.base_connector import BaseConnector


class BigQueryConnector(BaseConnector):

    def __init__(self, credentials: dict, datasets_filter: list = None, **kwargs):
        super().__init__(credentials=credentials)
        self.project_id = credentials.get("project_id")
        self.client = None
        self.datasets_filter = datasets_filter

    async def connect(self):
        try:
            gcp_credentials = service_account.Credentials.from_service_account_info(
                self.credentials
            )
            self.client = bigquery.Client(
                credentials=gcp_credentials, project=self.project_id
            )
        except google.auth.exceptions.RefreshError as e:
            raise google.auth.exceptions.DefaultCredentialsError(
                f"Invalid or expired BigQuery credentials: {e}"
            )
        except Exception as e:
            raise

    async def verify_credentials(self):
        try:
            self.client.list_datasets(max_results=1)
            return True
        except Exception as e:
            return False

    async def execute_query(
        self, query: str, params: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        # logger.debug(f"Executing query: {query}")
        try:
            # Run the query in a separate thread to avoid blocking the event loop
            loop = asyncio.get_event_loop()
            if params:
                job_config = bigquery.QueryJobConfig(query_parameters=params)
                result = await loop.run_in_executor(
                    None,
                    lambda: self.client.query(query, job_config=job_config).result(),
                )
            else:
                result = await loop.run_in_executor(
                    None, lambda: self.client.query(query).result()
                )
            return [dict(row.items()) for row in result]
        except Exception as e:
            # logger.error(f"Query error: {e}")
            raise

    async def list_tables(self) -> List[str]:
        # logger.debug("Listing tables")
        loop = asyncio.get_event_loop()
        try:
            # validation for non-null values in dataset_filters
            if self.datasets_filter and [
                x for x in self.datasets_filter if x and x.strip()
            ]:
                datasets = [
                    await loop.run_in_executor(
                        None, lambda ds=ds: self.client.dataset(ds)
                    )
                    for ds in self.datasets_filter
                ]
            else:
                datasets = await loop.run_in_executor(
                    None, lambda: list(self.client.list_datasets())
                )

            tables = []
            for dataset in datasets:
                dataset_tables = await loop.run_in_executor(
                    None,
                    lambda ds=dataset: list(self.client.list_tables(ds.dataset_id)),
                )
                tables.extend(
                    [
                        f"{dataset.dataset_id}.{table.table_id}"
                        for table in dataset_tables
                    ]
                )
            return tables
        except Exception as e:
            # logger.error(f"Error listing tables: {e}")
            raise

    async def describe_table(self, table_name: str) -> List[Dict[str, Any]]:
        # logger.debug(f"Describing table: {table_name}")
        parts = table_name.split(".")
        if len(parts) != 3:
            raise ValueError(f"Invalid table name: {table_name}")
        project, dataset_id, table_id = parts
        query = f"""
            SELECT ddl
            FROM {project}.{dataset_id}.INFORMATION_SCHEMA.TABLES
            WHERE table_name = @table_name;
        """
        params = [bigquery.ScalarQueryParameter("table_name", "STRING", table_id)]
        return await self.execute_query(query, params)

    async def execute_query_batched(
            self,
            query: str,
            batch_size: int = 200000,
            offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Execute a query with pagination using LIMIT and OFFSET.

        Args:
            query (str): SQL query to execute
            batch_size (int): Number of rows to fetch (LIMIT)
            offset (int): Number of rows to skip (OFFSET)

        Returns:
            List[Dict[str, Any]]: Query results for the specified batch
        """
        try:
            loop = asyncio.get_event_loop()

            # Remove trailing semicolon and whitespace
            paginated_query = query.rstrip().rstrip(';').strip()
            
            # Remove any existing LIMIT and OFFSET clauses to avoid syntax errors
            paginated_query = re.sub(r'\s+LIMIT\s+\d+', '', paginated_query, flags=re.IGNORECASE)
            paginated_query = re.sub(r'\s+OFFSET\s+\d+', '', paginated_query, flags=re.IGNORECASE)
            
            # Add LIMIT and OFFSET to query
            paginated_query += f" LIMIT {batch_size} OFFSET {offset}"

            result = await loop.run_in_executor(
                None, lambda: self.client.query(paginated_query).result()
            )
            return [dict(row.items()) for row in result]
        except Exception as e:
            raise

    async def close(self):
        """Close the BigQuery client connection."""
        if self.client:
            await asyncio.get_event_loop().run_in_executor(None, self.client.close)
            self.client = None
