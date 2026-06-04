"""
Base Data Access Object for Synapse library.

Provides common CRUD operations for database entities.
"""

from typing import Any, List, Optional, Type, TypeVar

from sqlalchemy import inspect, update, delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified, flag_dirty
from sqlalchemy.exc import IntegrityError

T = TypeVar("T")


class BaseDAO:
    """
    Base Data Access Object providing common database operations.

    Attributes:
        session: SQLAlchemy async session for database operations
        db_model: SQLAlchemy model class for this DAO
    """

    def __init__(self, session: AsyncSession, db_model: Type[T]):
        """
        Initialize BaseDAO.

        Args:
            session: SQLAlchemy async session
            db_model: SQLAlchemy model class
        """
        self.session = session
        self.db_model = db_model

    async def _flush(self) -> None:
        """Flush pending changes to the database."""
        await self.session.flush()

    async def _commit(self) -> None:
        """Commit the current transaction."""
        await self.session.commit()

    async def _execute_query(self, query):
        """Execute a query and return the result."""
        return await self.session.execute(query)

    def get_orm_object(self, **kwargs) -> T:
        """
        Create an ORM object instance.

        Args:
            **kwargs: Field values for the model

        Returns:
            Model instance
        """
        return self.db_model(**kwargs)

    def add_object(self, create_object_dict: Optional[dict] = None, **create_kwargs) -> T:
        """
        Add an object to the session.

        Args:
            create_object_dict: Dictionary of field values
            **create_kwargs: Field values as keyword arguments

        Returns:
            Added model instance
        """
        kwargs = create_object_dict or create_kwargs
        orm_object = self.get_orm_object(**kwargs)
        self.session.add(orm_object)
        return orm_object

    @staticmethod
    def flag_modified(orm_obj: Any, key: str) -> None:
        """Mark an attribute as modified."""
        flag_modified(orm_obj, key=key)

    @staticmethod
    def flag_dirty(orm_obj: Any) -> None:
        """Mark an object as dirty."""
        flag_dirty(orm_obj)

    async def create(self, create_object_dict: Optional[dict] = None, **create_kwargs) -> T:
        """
        Create and persist an object.

        Args:
            create_object_dict: Dictionary of field values
            **create_kwargs: Field values as keyword arguments

        Returns:
            Created model instance
        """
        orm_object = self.add_object(create_object_dict, **create_kwargs)
        await self._commit()
        return orm_object

    async def update_by_pk(
        self,
        pk_values,
        update_values_dict: Optional[dict] = None,
        **update_kwargs
    ):
        """
        Update objects by primary key.

        Args:
            pk_values: Primary key value(s) to update
            update_values_dict: Dictionary of update values
            **update_kwargs: Update values as keyword arguments

        Returns:
            Update result
        """
        if not isinstance(pk_values, list):
            pk_values = [pk_values]

        pk_field_name = inspect(self.db_model).primary_key[0].name
        pk_field = getattr(self.db_model, pk_field_name)
        kwargs = update_values_dict or update_kwargs

        update_query = (
            update(self.db_model)
            .where(pk_field.in_(pk_values))
            .values(**kwargs)
        )
        return await self._execute_query(update_query)

    async def get_by_pk(self, pk_value) -> Optional[T]:
        """
        Get an object by primary key.

        Args:
            pk_value: Primary key value

        Returns:
            Model instance or None
        """
        return await self.session.get(self.db_model, pk_value)

    async def delete_by_pk(self, pk_value) -> bool:
        """
        Delete an object by primary key.

        Args:
            pk_value: Primary key value

        Returns:
            True if deleted, False if not found
        """
        obj = await self.get_by_pk(pk_value)
        if obj:
            await self.session.delete(obj)
            await self._commit()
            return True
        return False

    async def bulk_insert(self, mappings: List[dict]) -> None:
        """
        Bulk insert multiple objects.

        Args:
            mappings: List of dictionaries containing field values

        Raises:
            IntegrityError: If insert violates constraints
        """
        try:
            await self.session.run_sync(
                lambda ses: ses.bulk_insert_mappings(self.db_model, mappings)
            )
            await self.session.commit()
        except IntegrityError as e:
            await self.session.rollback()
            raise e

    async def get_all(self, limit: Optional[int] = None) -> List[T]:
        """
        Get all objects of this type.

        Args:
            limit: Maximum number of results

        Returns:
            List of model instances
        """
        query = select(self.db_model)
        if limit:
            query = query.limit(limit)

        result = await self._execute_query(query)
        return result.scalars().all()
