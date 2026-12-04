export interface ProductCategory {
  id: number
  name: string
  slug: string
}

export interface ProductSubject {
  id: number
  name: string
  district: string
}

export interface ProductImage {
  source_url?: string | null
  credit?: string | null
  license?: string | null
  id: number
  image_url: string
  is_primary: boolean
  sort_order: number
}

export interface ProductPublicSource {
  id: number
  title: string
  document_number: string | null
  issuing_body: string | null
  published_at: string | null
  source_url: string
  verification_level: 'A' | 'B1'
}

export interface ProductRelatedLocation {
  id: number
  name: string
  slug: string
  type_label: string
  district: string
}

export interface ProductFilterOptions {
  districts: string[]
}

/** Căn cứ công khai: giấy chứng nhận trong hệ thống, quyết định chính thức, hoặc nguồn công khai chưa đối chiếu. */
export type ProductVerification = 'certificate' | 'decision' | 'public_source'

export interface ProductListItem {
  verification?: ProductVerification
  id: number
  name: string
  slug: string
  star: number
  price: number | null
  unit: string | null
  description: string
  rating_avg: number
  vietgap_code: string | null
  primary_image_url: string | null
  category: ProductCategory
  subject: ProductSubject
  created_at: string
}

export interface ProductDetail extends ProductListItem {
  cert_code: string | null
  cert_year: number | null
  cert_issued_at: string | null
  cert_expires_at: string | null
  issuing_authority: string | null
  story: string | null
  ingredients: string | null
  usage_instructions: string | null
  views: number
  images: ProductImage[]
  recognition_sources: ProductPublicSource[]
  related_locations?: ProductRelatedLocation[]
  updated_at: string
}

export type ProductSort = 'featured' | 'newest' | 'name' | '-name' | 'price' | '-price' | 'rating'

export interface ProductFilters {
  page?: number
  page_size?: number
  search?: string
  category?: string
  star?: number
  district?: string
  min_price?: number
  max_price?: number
  sort?: ProductSort
}

export interface ProductListResponse {
  items: ProductListItem[]
  page: number
  page_size: number
  total: number
}
