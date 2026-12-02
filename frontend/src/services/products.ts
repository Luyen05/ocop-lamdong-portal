import { cacheKey, cachedGet } from '@/services/cache'
import http from '@/services/http'
import type {
  ProductDetail,
  ProductFilterOptions,
  ProductFilters,
  ProductListResponse,
} from '@/types/product'

export async function getProducts(filters: ProductFilters = {}): Promise<ProductListResponse> {
  return cachedGet(cacheKey('products', filters), async () => {
    const response = await http.get<ProductListResponse>('/products', { params: filters })
    return response.data
  })
}

export async function getProduct(slug: string): Promise<ProductDetail> {
  const response = await http.get<ProductDetail>(`/products/${encodeURIComponent(slug)}`)
  return response.data
}

export async function getProductFilterOptions(): Promise<ProductFilterOptions> {
  return cachedGet(cacheKey('product-filter-options'), async () => {
    const response = await http.get<ProductFilterOptions>('/products/filter-options')
    return response.data
  })
}
