import { cacheKey, cachedGet } from '@/services/cache'
import http from '@/services/http'
import type {
  Coordinate,
  LocationDetail,
  LocationFilterOptions,
  LocationFilters,
  LocationListResponse,
  LocationKindFilter,
  LocationType,
  MapFeatureCollection,
  MapFilters,
  NearbyLocationResponse,
  ProductLocationResponse,
  PublicSubjectDetail,
  RouteResponse,
  TourDetail,
  TourListItem,
} from '@/types/location'

export async function getLocations(filters: LocationFilters = {}): Promise<LocationListResponse> {
  return cachedGet(cacheKey('locations', filters), async () => {
    const response = await http.get<LocationListResponse>('/locations', { params: filters })
    return response.data
  })
}

export async function getLocation(slug: string): Promise<LocationDetail> {
  const response = await http.get<LocationDetail>(`/locations/${encodeURIComponent(slug)}`)
  return response.data
}

export async function getLocationFilterOptions(
  kind: LocationKindFilter = 'attraction',
): Promise<LocationFilterOptions> {
  return cachedGet(cacheKey('location-filter-options', kind), async () => {
    const response = await http.get<LocationFilterOptions>('/locations/filter-options', { params: { kind } })
    return response.data
  })
}

export async function getMapLocations(filters: MapFilters = {}): Promise<MapFeatureCollection> {
  return cachedGet(cacheKey('map-locations', filters), async () => {
    const response = await http.get<MapFeatureCollection>('/map/locations', { params: filters })
    return response.data
  })
}

export async function getNearbyLocations(
  origin: Coordinate,
  options: { radiusKm?: number; limit?: number; type?: LocationType; kind?: LocationKindFilter } = {},
): Promise<NearbyLocationResponse> {
  const response = await http.get<NearbyLocationResponse>('/map/nearby', {
    params: {
      latitude: origin.latitude,
      longitude: origin.longitude,
      radius_km: options.radiusKm,
      limit: options.limit,
      type: options.type,
      kind: options.kind,
    },
  })
  return response.data
}

export async function getRoute(destinationSlug: string, origin: Coordinate): Promise<RouteResponse> {
  const response = await http.get<RouteResponse>('/map/route', {
    params: {
      destination: destinationSlug,
      from_latitude: origin.latitude,
      from_longitude: origin.longitude,
    },
    // Dịch vụ OSRM bên ngoài có thể chậm hơn các API nội bộ.
    timeout: 20_000,
  })
  return response.data
}

/** Nơi mua, xem hoặc sản xuất một sản phẩm (cửa hàng và điểm du lịch đã duyệt). */
export async function getProductLocations(slug: string): Promise<ProductLocationResponse> {
  return cachedGet(cacheKey('product-locations', slug), async () => {
    const response = await http.get<ProductLocationResponse>(
      `/products/${encodeURIComponent(slug)}/locations`,
    )
    return response.data
  })
}

/** Chủ thể đã duyệt cùng mọi điểm và sản phẩm công khai của chủ thể. */
export async function getPublicSubject(id: number): Promise<PublicSubjectDetail> {
  return cachedGet(cacheKey('public-subject', id), async () => {
    const response = await http.get<PublicSubjectDetail>(`/subjects/${id}`)
    return response.data
  })
}

/** Các tuyến tham quan đang công khai. */
export async function getTours(): Promise<TourListItem[]> {
  return cachedGet(cacheKey('tours'), async () => {
    const response = await http.get<TourListItem[]>('/tours')
    return response.data
  })
}

export async function getTour(slug: string): Promise<TourDetail> {
  return cachedGet(cacheKey('tour', slug), async () => {
    const response = await http.get<TourDetail>(`/tours/${encodeURIComponent(slug)}`)
    return response.data
  })
}
