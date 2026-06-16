from typing import Optional, List
from sqlalchemy import select, update, delete
from datetime import datetime, date

from db.database import new_session
from models.products import ProductSkuOrm, ProductReleaseOrm
from schemas.products import SProductSkuCreate, SProductSkuUpdate, SProductReleaseCreate, SProductReleaseUpdate, SProductSkuUpdateBulk


class ProductSkuRepository:
    @classmethod
    async def create_product_sku(cls, data: SProductSkuCreate) -> ProductSkuOrm:
        async with new_session() as session:
            product_dict = data.model_dump()
            if product_dict.get('created_at') is None:
                # Используем naive datetime как в tasks
                product_dict['created_at'] = datetime.now()
            
            product = ProductSkuOrm(**product_dict)
            session.add(product)
            await session.flush()
            await session.commit()
            return product

    @classmethod
    async def get_product_sku_by_id(cls, product_id: int) -> Optional[ProductSkuOrm]:
        async with new_session() as session:
            query = select(ProductSkuOrm).where(ProductSkuOrm.id == product_id)
            result = await session.execute(query)
            return result.scalar_one_or_none()

    @classmethod
    async def get_all_product_skus(cls, is_active: Optional[bool] = None, line_id: Optional[int] = None, section_id: Optional[int] = None) -> List[ProductSkuOrm]:
        async with new_session() as session:
            query = select(ProductSkuOrm)
            if is_active is not None:
                query = query.where(ProductSkuOrm.is_active == is_active)
            if line_id is not None:
                query = query.where(ProductSkuOrm.line_id == line_id)
            if section_id is not None:
                query = query.where(ProductSkuOrm.section_id == section_id)
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def update_product_sku(cls, product_id: int, data: SProductSkuUpdate) -> Optional[ProductSkuOrm]:
        async with new_session() as session:
            update_data = data.model_dump(exclude_unset=True)
            if update_data:
                query = (
                    update(ProductSkuOrm)
                    .where(ProductSkuOrm.id == product_id)
                    .values(**update_data)
                    .returning(ProductSkuOrm)
                )
                result = await session.execute(query)
                await session.commit()
                return result.scalar_one_or_none()
            return None

    @classmethod
    async def delete_product_sku(cls, product_id: int) -> bool:
        async with new_session() as session:
            query = delete(ProductSkuOrm).where(ProductSkuOrm.id == product_id)
            result = await session.execute(query)
            await session.commit()
            return result.rowcount > 0

    @classmethod
    async def update_product_skus_bulk(cls, data: SProductSkuUpdateBulk) -> List[ProductSkuOrm]:
        """Массовое обновление продуктов SKU"""
        async with new_session() as session:
            updated_products = []
            
            for update_item in data.updates:
                product_id = update_item.id
                update_data = update_item.data
                
                if not product_id:
                    continue
                
                # Получаем поля для обновления
                try:
                    update_fields = update_data.model_dump(exclude_unset=True)
                    
                    if update_fields:
                        query = (
                            update(ProductSkuOrm)
                            .where(ProductSkuOrm.id == product_id)
                            .values(**update_fields)
                            .returning(ProductSkuOrm)
                        )
                        result = await session.execute(query)
                        updated_product = result.scalar_one_or_none()
                        
                        if updated_product:
                            updated_products.append(updated_product)
                            
                except Exception as e:
                    # Логируем ошибку, но продолжаем обработку остальных элементов
                    print(f"Ошибка при обновлении SKU с ID {product_id}: {e}")
                    continue
            
            await session.commit()
            return updated_products


class ProductReleaseRepository:
    @classmethod
    async def create_product_release(cls, data: SProductReleaseCreate) -> ProductReleaseOrm:
        async with new_session() as session:
            release_dict = data.model_dump()
            if release_dict.get('created_at') is None:
                # Используем naive datetime как в tasks
                release_dict['created_at'] = datetime.now()
            
            release = ProductReleaseOrm(**release_dict)
            session.add(release)
            await session.flush()
            await session.commit()
            return release

    @classmethod
    async def get_product_release_by_id(cls, release_id: int) -> Optional[ProductReleaseOrm]:
        async with new_session() as session:
            query = select(ProductReleaseOrm).where(ProductReleaseOrm.id == release_id)
            result = await session.execute(query)
            return result.scalar_one_or_none()

    @classmethod
    async def get_all_product_releases(
        cls, 
        sku_id: Optional[int] = None,
        line_id: Optional[int] = None,
        supervisor_id: Optional[int] = None,
        type_filter: Optional[str] = None,
        release_date: Optional[date] = None,
        release_date_from: Optional[date] = None,
        release_date_to: Optional[date] = None,
    ) -> List[ProductReleaseOrm]:
        async with new_session() as session:
            query = select(ProductReleaseOrm)
            
            if sku_id is not None:
                query = query.where(ProductReleaseOrm.sku_id == sku_id)
            if line_id is not None:
                query = query.where(ProductReleaseOrm.line_id == line_id)
            if supervisor_id is not None:
                query = query.where(ProductReleaseOrm.supervisor_id == supervisor_id)
            if type_filter is not None:
                query = query.where(ProductReleaseOrm.type == type_filter)
            if release_date is not None:
                query = query.where(ProductReleaseOrm.release_date == release_date)
            if release_date_from is not None:
                query = query.where(ProductReleaseOrm.release_date >= release_date_from)
            if release_date_to is not None:
                query = query.where(ProductReleaseOrm.release_date <= release_date_to)
                
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def update_product_release(cls, release_id: int, data: SProductReleaseUpdate) -> Optional[ProductReleaseOrm]:
        async with new_session() as session:
            update_data = data.model_dump(exclude_unset=True)
            if update_data:
                query = (
                    update(ProductReleaseOrm)
                    .where(ProductReleaseOrm.id == release_id)
                    .values(**update_data)
                    .returning(ProductReleaseOrm)
                )
                result = await session.execute(query)
                await session.commit()
                return result.scalar_one_or_none()
            return None

    @classmethod
    async def delete_product_release(cls, release_id: int) -> bool:
        async with new_session() as session:
            query = delete(ProductReleaseOrm).where(ProductReleaseOrm.id == release_id)
            result = await session.execute(query)
            await session.commit()
            return result.rowcount > 0

    @classmethod
    async def delete_product_releases_bulk(cls, release_ids: list[int]) -> int:
        """Массовое удаление выработки продукции"""
        async with new_session() as session:
            query = delete(ProductReleaseOrm).where(ProductReleaseOrm.id.in_(release_ids))
            result = await session.execute(query)
            await session.commit()
            return result.rowcount 
