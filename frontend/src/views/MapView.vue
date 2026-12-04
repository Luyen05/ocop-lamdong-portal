<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import LeafletMap from '@/components/map/LeafletMap.vue'
import MapLegend from '@/components/map/MapLegend.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import { getApiErrorMessage } from '@/services/api-error'
import { getCategories } from '@/services/categories'
import { authStore } from '@/stores/auth'
import {
  getLocationFilterOptions,
  getMapLocations,
  getNearbyLocations,
  getProductLocations,
  getPublicSubject,
  getRoute,
  getTour,
  getTours,
} from '@/services/locations'
import type { Category } from '@/types/category'
import type {
  Coordinate,
  LocationKindFilter,
  LocationType,
  LocationTypeOption,
  MapFeature,
  NearbyLocation,
  RouteResponse,
  TourDetail,
  TourListItem,
} from '@/types/location'
import {
  externalDirectionsUrl,
  featureKind,
  formatDistance,
  formatDuration,
  formatTicketPrice,
  hasValidCoordinates,
  isInsideLamDong,
  isLocationType,
  isSameQuery,
  locationTypeStyle,
  matchesNearbyFilters,
  mergeQuery,
  nearbyToFeature,
  productRoleLabel,
  safeExternalUrl,
  sortVietnamese,
  splitMappableFeatures,
  telephoneHref,
  uniqueProductCategories,
} from '@/utils/location'
import { scrollBehavior } from '@/utils/motion'

const DEFAULT_RADIUS_KM = 50
const RADIUS_OPTIONS_KM = [10, 25, 50, 100]
const NEARBY_LIMIT = 5
// /map/nearby chỉ lọc theo loại hình; khi cần lọc thêm địa bàn/từ khóa phía client thì lấy rộng hơn rồi cắt.
const NEARBY_FETCH_LIMIT = 50
// Dưới 992px bố cục xếp dọc: bản đồ ở trên, panel ở dưới.
const COMPACT_QUERY = '(max-width: 991.98px)'

interface MapFilterState {
  search: string
  type: LocationType | ''
  district: string
  /** Lớp bản đồ: điểm du lịch, cửa hàng hoặc tất cả (lọc phía client trên dữ liệu đã tải). */
  kind: LocationKindFilter
  /** Slug sản phẩm: chỉ hiện nơi bán, nơi sản xuất, nơi giới thiệu sản phẩm này. */
  product: string
  /** Mã chủ thể (số): chỉ hiện các điểm của chủ thể này. */
  subject: string
  /** Slug nhóm sản phẩm: chỉ hiện điểm có sản phẩm thuộc nhóm. */
  category: string
  /** Slug tuyến tham quan: chỉ hiện các chặng của tuyến, nối theo thứ tự. */
  tour: string
}

interface ProductContext {
  id: number
  name: string
  slug: string
}

interface SubjectContext {
  id: number
  name: string
  locationCount: number
  productCount: number
}

const route = useRoute()
const router = useRouter()
const canAddLocation = computed(() => authStore.currentUser.value?.role === 'subject')

// Mọi điểm theo bộ lọc gửi lên máy chủ; lớp (kind) lọc tiếp ở phía client để chuyển lớp tức thì và đếm đủ số điểm mỗi lớp.
const allFeatures = ref<MapFeature[]>([])
// Điểm chọn từ "Điểm gần bạn" nhưng nằm ngoài bộ lọc hiện tại: thêm tạm vào tập hiển thị.
const extraFeatures = ref<MapFeature[]>([])
const typeOptions = ref<LocationTypeOption[]>([])
const categories = ref<Category[]>([])
const productContext = ref<ProductContext | null>(null)
const tours = ref<TourListItem[]>([])
const tourDetail = ref<TourDetail | null>(null)
const subjectContext = ref<SubjectContext | null>(null)
const contextMessage = ref('')
const viewMode = ref<'list' | 'detail'>('list')
const districts = ref<string[]>([])
const isLoading = ref(false)
const errorMessage = ref('')
const selectedSlug = ref<string | null>(null)
const selectedMarkerPosition = ref<{ x: number; y: number; width: number; height: number } | null>(null)

const userPosition = ref<Coordinate | null>(null)
const isLocating = ref(false)
const locationMessage = ref('')
const nearby = ref<NearbyLocation[]>([])
const isLoadingNearby = ref(false)
const radiusKm = ref(DEFAULT_RADIUS_KM)

const routeResult = ref<RouteResponse | null>(null)
const isRouting = ref(false)
const routeMessage = ref('')
let latestRequestId = 0
let latestNearbyId = 0

const isCompact = ref(false)
const selectedCard = ref<HTMLElement | null>(null)
const cardHeight = ref(0)
const cardWidth = ref(0)
let cardObserver: ResizeObserver | null = null
const selectedImageFailed = ref(false)
const allLocationsTitle = ref<HTMLElement | null>(null)
const leafletMap = ref<InstanceType<typeof LeafletMap> | null>(null)
const panelToggle = ref<HTMLButtonElement | null>(null)
const nearbyTitle = ref<HTMLElement | null>(null)
/** Máy tính: ẩn bảng bên trái để xem bản đồ rộng hơn. */
const isPanelCollapsed = ref(false)
let compactQuery: MediaQueryList | null = null

function queryText(value: unknown): string {
  return typeof value === 'string' ? value.trim() : ''
}

function filtersFromQuery(query: Record<string, unknown>): MapFilterState {
  const type = queryText(query.type)
  const kind = queryText(query.kind)
  const subject = queryText(query.subject)
  return {
    search: queryText(query.search).slice(0, 150),
    type: isLocationType(type) ? type : '',
    district: queryText(query.district).slice(0, 100),
    kind: kind === 'attraction' || kind === 'shop' ? kind : 'all',
    product: queryText(query.product).slice(0, 255),
    subject: /^\d{1,12}$/.test(subject) ? subject : '',
    category: queryText(query.category).slice(0, 150),
    tour: queryText(query.tour).slice(0, 255),
  }
}

function sameFilters(first: MapFilterState, second: MapFilterState): boolean {
  return (Object.keys(first) as Array<keyof MapFilterState>).every((key) => first[key] === second[key])
}

// `filters` là giá trị trong ô nhập; `applied` là bộ lọc đã áp dụng (khớp URL và dữ liệu đang hiển thị).
const filters = reactive<MapFilterState>(filtersFromQuery(route.query))
const applied = reactive<MapFilterState>({ ...filters })

const features = computed(() => {
  const byKind =
    applied.kind === 'all'
      ? allFeatures.value
      : allFeatures.value.filter((feature) => featureKind(feature) === applied.kind)
  if (!applied.tour || !tourDetail.value) return byKind
  const stopSlugs = new Set(tourDetail.value.stops.map((stop) => stop.location.slug))
  return byKind.filter((feature) => stopSlugs.has(feature.properties.slug))
})
const kindCounts = computed(() => {
  const counts = { all: allFeatures.value.length, attraction: 0, shop: 0 }
  for (const feature of allFeatures.value) counts[featureKind(feature)] += 1
  return counts
})
const linkedProductRole = (feature: MapFeature) =>
  feature.properties.products?.find((product) => product.slug === applied.product)?.role
/** Khi lọc theo sản phẩm: nối từng nơi sản xuất với nơi bán bằng đường nét đứt (tối đa 12 cặp). */
const productLinks = computed<Array<[string, string]>>(() => {
  if (applied.tour && tourDetail.value) {
    // Tuyến tham quan: nối các chặng liên tiếp theo thứ tự (chỉ chặng đang hiển thị).
    const present = new Set(features.value.map((feature) => feature.properties.slug))
    const slugs = tourDetail.value.stops.map((stop) => stop.location.slug).filter((slug) => present.has(slug))
    return slugs.slice(1).map((slug, index) => [slugs[index], slug] as [string, string])
  }
  if (!applied.product) return []
  const producers = features.value.filter((feature) => linkedProductRole(feature) === 'produced_here')
  const sellers = features.value.filter((feature) => linkedProductRole(feature) === 'sold_here')
  const pairs: Array<[string, string]> = []
  for (const producer of producers) {
    for (const seller of sellers) pairs.push([producer.properties.slug, seller.properties.slug])
  }
  return pairs.slice(0, 12)
})
const mapPanel = ref<HTMLElement | null>(null)
/** Danh sách gom theo loại hình, giữ thứ tự xuất hiện; mỗi nhóm đóng mở được. */
const groupedLocations = computed(() => {
  const groups = new Map<string, { type: string; label: string; items: MapFeature[] }>()
  for (const feature of features.value) {
    const { type, type_label: label } = feature.properties
    const group = groups.get(type)
    if (group) group.items.push(feature)
    else groups.set(type, { type, label, items: [feature] })
  }
  return [...groups.values()]
})
const collapsedGroups = reactive<Record<string, boolean>>({})
/** Chưa tải xong hoặc tải lỗi thì chưa biết số lượng: không hiện "0". */
const hasCounts = computed(() => !isLoading.value && !errorMessage.value)
const displayFeatures = computed(() => {
  // Không có điểm tạm thì trả đúng mảng gốc: LeafletMap chỉ vẽ lại marker khi tham chiếu mảng đổi.
  if (!extraFeatures.value.length) return features.value
  const present = new Set(features.value.map((feature) => feature.properties.slug))
  return [...features.value, ...extraFeatures.value.filter((feature) => !present.has(feature.properties.slug))]
})
const selectedHasOwnImage = computed(
  () => Boolean(selectedFeature.value?.properties.primary_image_url) && !selectedImageFailed.value,
)
const selectedFeature = computed(
  () => displayFeatures.value.find((feature) => feature.properties.slug === selectedSlug.value) ?? null,
)
const selectedProductCategories = computed(() => uniqueProductCategories(selectedFeature.value?.properties.products))
/** Đánh giá, số sản phẩm, giờ mở cửa: chỉ nối mục có dữ liệu để không thừa dấu chấm ở đầu dòng. */
const selectedMeta = computed(() => {
  const properties = selectedFeature.value?.properties
  if (!properties) return ''
  return [
    properties.rating_avg ? `★ ${properties.rating_avg.toFixed(1)}` : '',
    properties.products?.length ? `${properties.products.length} sản phẩm OCOP` : '',
    properties.opening_hours ?? '',
  ]
    .filter(Boolean)
    .join(' · ')
})
const isOutsideFilter = computed(
  () =>
    Boolean(selectedFeature.value) &&
    !features.value.some((feature) => feature.properties.slug === selectedSlug.value),
)
const mappable = computed(() => splitMappableFeatures(features.value).mappable)
const mappableCount = computed(() => splitMappableFeatures(displayFeatures.value).mappable.length)
const unmappableCount = computed(() => splitMappableFeatures(displayFeatures.value).unmappable.length)
const selectedCoordinates = computed(() => {
  if (!selectedFeature.value || !hasValidCoordinates(selectedFeature.value)) return null
  const [longitude, latitude] = selectedFeature.value.geometry.coordinates
  return { latitude, longitude }
})
const routeIntent = computed(() => route.query.action === 'route' && route.query.diem === selectedSlug.value)
const routeLine = computed(() => routeResult.value?.geometry.coordinates ?? null)
const directionsUrl = computed(() =>
  selectedCoordinates.value
    ? externalDirectionsUrl(selectedCoordinates.value.latitude, selectedCoordinates.value.longitude)
    : '',
)
const hasFilters = computed(() =>
  Boolean(
    filters.search ||
      filters.type ||
      filters.district ||
      filters.product ||
      filters.subject ||
      filters.category ||
      filters.tour,
  ),
)
const districtOptions = computed(() =>
  filters.district && !districts.value.includes(filters.district)
    ? [...districts.value, filters.district]
    : districts.value,
)
const hasNearbyFilters = computed(() => Boolean(applied.search || applied.district))
/**
 * Trên máy tính, thẻ nằm cạnh marker (bên phải nếu marker ở nửa trái, ngược lại bên trái) và được kẹp theo chiều dọc
 * để không bao giờ bị cắt ở mép trên hay mép dưới khung bản đồ, dù thẻ cao bao nhiêu.
 */
const mapInfoStyle = computed(() => {
  const position = selectedMarkerPosition.value
  if (isCompact.value || !position) return undefined
  const placeRight = position.x < position.width / 2
  const height = cardHeight.value || 320
  const width = cardWidth.value || 390
  const margin = 12
  // Chừa 64px bên trái cho nút phóng to/thu nhỏ của bản đồ.
  const controlsGap = 64
  const top = Math.min(Math.max(position.y - height / 2, margin), Math.max(margin, position.height - height - margin))
  const left = placeRight
    ? Math.max(controlsGap, Math.min(position.x + 30, position.width - width - margin))
    : Math.max(controlsGap, position.x - 30 - width)
  return { left: `${left}px`, top: `${top}px` }
})
const mapInfoPlacement = computed(() => {
  const position = selectedMarkerPosition.value
  if (isCompact.value || !position) return 'default'
  return `${position.x < position.width / 2 ? 'right' : 'left'}-side`
})
/** Ghi bộ lọc/điểm chọn lên URL nhưng giữ các tham số còn lại; không gọi router khi query không đổi. */
function writeQuery(patch: Record<string, string | undefined>, mode: 'push' | 'replace' = 'replace'): void {
  const query = mergeQuery(route.query, patch)
  if (isSameQuery(query, route.query)) return
  void router[mode]({ name: 'map', query })
}

async function loadFeatures(): Promise<void> {
  const requestId = ++latestRequestId
  isLoading.value = true
  errorMessage.value = ''
  try {
    await resolveContexts()
    if (requestId !== latestRequestId) return
    const collection = await getMapLocations({
      search: applied.search || undefined,
      type: applied.type || undefined,
      district: applied.district || undefined,
      product_id: applied.product ? productContext.value?.id : undefined,
      subject_id: applied.subject ? subjectContext.value?.id : undefined,
      category: applied.category || undefined,
    })
    if (requestId !== latestRequestId) return
    allFeatures.value = collection.features
    // Chỉ giữ điểm "ngoài bộ lọc" khi nó vẫn đang được chọn và chưa nằm trong kết quả mới.
    keepExtras((extra) =>
      extra.properties.slug === selectedSlug.value &&
      !collection.features.some((feature) => feature.properties.slug === extra.properties.slug),
    )
    if (selectedSlug.value && !selectedFeature.value) clearSelection()
  } catch (error) {
    if (requestId !== latestRequestId) return
    allFeatures.value = []
    errorMessage.value = getApiErrorMessage(error, 'Không thể tải dữ liệu bản đồ. Vui lòng thử lại.')
  } finally {
    if (requestId === latestRequestId) isLoading.value = false
  }
}

/**
 * Bộ lọc theo sản phẩm hoặc chủ thể cần mã số và tên để hiển thị: tra một lần rồi nhớ lại.
 * Sản phẩm/chủ thể không còn công khai thì bỏ bộ lọc đó và báo cho người dùng.
 */
async function resolveContexts(): Promise<void> {
  contextMessage.value = ''
  if (!applied.product) productContext.value = null
  else if (productContext.value?.slug !== applied.product) {
    try {
      const result = await getProductLocations(applied.product)
      productContext.value = { id: result.product_id, name: result.product_name, slug: result.product_slug }
    } catch {
      productContext.value = null
      contextMessage.value = 'Không tìm thấy sản phẩm này nên bản đồ đang hiện tất cả địa điểm.'
      applied.product = ''
      filters.product = ''
      writeQuery({ product: undefined })
    }
  }
  if (!applied.tour) tourDetail.value = null
  else if (tourDetail.value?.slug !== applied.tour) {
    try {
      tourDetail.value = await getTour(applied.tour)
    } catch {
      tourDetail.value = null
      contextMessage.value = 'Không tìm thấy tuyến tham quan này nên bản đồ đang hiện tất cả địa điểm.'
      applied.tour = ''
      filters.tour = ''
      writeQuery({ tour: undefined })
    }
  }
  if (!applied.subject) subjectContext.value = null
  else if (String(subjectContext.value?.id ?? '') !== applied.subject) {
    try {
      const result = await getPublicSubject(Number(applied.subject))
      subjectContext.value = {
        id: result.id,
        name: result.name,
        locationCount: result.locations.length,
        productCount: result.products.length,
      }
    } catch {
      subjectContext.value = null
      contextMessage.value = 'Không tìm thấy chủ thể này nên bản đồ đang hiện tất cả địa điểm.'
      applied.subject = ''
      filters.subject = ''
      writeQuery({ subject: undefined })
    }
  }
}

async function loadTours(): Promise<void> {
  try {
    tours.value = await getTours()
  } catch {
    tours.value = []
  }
}

async function loadCategories(): Promise<void> {
  try {
    categories.value = (await getCategories()).items
  } catch {
    categories.value = []
  }
}

async function loadFilterOptions(): Promise<void> {
  try {
    // Lấy cả hai lớp để danh sách loại hình có đủ điểm du lịch lẫn cửa hàng.
    const options = await getLocationFilterOptions('all')
    typeOptions.value = options.types
    districts.value = sortVietnamese(options.districts)
  } catch {
    typeOptions.value = []
    districts.value = []
  }
}

/** Áp dụng bộ lọc trong ô nhập: ghi URL (push cho select, replace cho tìm kiếm) rồi tải lại. */
async function applyFilters(urlMode: 'push' | 'replace' | false = 'replace'): Promise<void> {
  filters.search = filters.search.trim()
  Object.assign(applied, filters)
  if (urlMode) {
    writeQuery(
      {
        search: applied.search,
        type: applied.type,
        district: applied.district,
        kind: applied.kind === 'all' ? undefined : applied.kind,
        product: applied.product,
        subject: applied.subject,
        category: applied.category,
        tour: applied.tour,
      },
      urlMode,
    )
  }
  await loadFeatures()
  if (userPosition.value) await loadNearby(userPosition.value)
}

async function clearFilters(): Promise<void> {
  Object.assign(filters, { search: '', type: '', district: '', product: '', subject: '', category: '', tour: '' })
  await applyFilters('push')
}

/** Chuyển lớp (tất cả, điểm du lịch, cửa hàng): lọc phía client nên không cần tải lại bản đồ. */
async function selectKind(kind: LocationKindFilter): Promise<void> {
  if (applied.kind === kind) return
  filters.kind = kind
  applied.kind = kind
  writeQuery({ kind: kind === 'all' ? undefined : kind }, 'push')
  if (selectedSlug.value && !selectedFeature.value) clearSelection()
  if (userPosition.value) await loadNearby(userPosition.value)
}

async function selectCategory(slug: string): Promise<void> {
  filters.category = filters.category === slug ? '' : slug
  await applyFilters('push')
}

async function clearProductFilter(): Promise<void> {
  filters.product = ''
  filters.subject = ''
  filters.tour = ''
  await applyFilters('push')
}

/** Chọn một tuyến: bỏ các bộ lọc khác để đủ mọi chặng của tuyến hiện trên bản đồ. */
async function selectTour(slug: string): Promise<void> {
  Object.assign(filters, { search: '', type: '', district: '', product: '', subject: '', category: '', tour: slug })
  await applyFilters('push')
  // Nút vừa bấm nằm cuối bảng và biến mất: đưa về đầu để thấy bản đồ và danh sách chặng.
  await nextTick()
  if (mapPanel.value) mapPanel.value.scrollTop = 0
  if (isCompact.value) window.scrollTo({ top: 0 })
}

async function selectLegendType(type: LocationType | ''): Promise<void> {
  filters.type = type
  await applyFilters('push')
}

/** Chỉ gán lại khi thật sự có điểm bị bỏ, tránh đổi tham chiếu mảng làm bản đồ vẽ lại toàn bộ marker. */
function keepExtras(predicate: (feature: MapFeature) => boolean): void {
  if (!extraFeatures.value.length) return
  const kept = extraFeatures.value.filter(predicate)
  if (kept.length !== extraFeatures.value.length) extraFeatures.value = kept
}

function clearRoute(): void {
  routeResult.value = null
  routeMessage.value = ''
}

function clearSelection(): void {
  selectedSlug.value = null
  selectedMarkerPosition.value = null
  selectedImageFailed.value = false
  keepExtras(() => false)
  clearRoute()
  writeQuery({ diem: undefined, action: undefined })
}

async function closeSelection(): Promise<void> {
  clearSelection()
  // Nút đóng biến mất cùng thẻ: đưa focus về đầu danh sách để người dùng bàn phím không bị mất vị trí.
  await nextTick()
  if (isPanelCollapsed.value && !isCompact.value) panelToggle.value?.focus()
  else allLocationsTitle.value?.focus()
}

/** Nút định vị trên bản đồ: kết quả và thông báo nằm trong bảng, nên trên máy tính mở bảng và cuộn tới đó. */
async function locateFromMap(): Promise<void> {
  if (!isCompact.value) isPanelCollapsed.value = false
  await locateUser('nearby')
  if (isCompact.value) return
  await nextTick()
  nearbyTitle.value?.scrollIntoView?.({ block: 'nearest', behavior: scrollBehavior() })
}

function selectLocation(slug: string): void {
  if (slug === selectedSlug.value) {
    void revealSelectedCard()
    return
  }
  selectedSlug.value = slug
  selectedImageFailed.value = false
  keepExtras((feature) => feature.properties.slug === slug)
  clearRoute()
  writeQuery({ diem: slug, action: undefined })
  void revealSelectedCard()
}

function selectNearby(item: NearbyLocation): void {
  // Điểm gần bạn có thể không thuộc bộ lọc hiện tại: thêm tạm để vẫn có thẻ thông tin và marker.
  if (!features.value.some((feature) => feature.properties.slug === item.slug)) {
    extraFeatures.value = [nearbyToFeature(item)]
  }
  selectLocation(item.slug)
}

/** Phần khung nhìn bị che bởi header dính ở trên và thanh điều hướng dưới (chỉ có trên điện thoại). */
function viewportInsets(): { top: number; bottom: number } {
  const header = document.querySelector<HTMLElement>('.site-header')
  const tabbar = document.querySelector<HTMLElement>('.mobile-tabbar')
  return {
    top: Math.max(0, header?.getBoundingClientRect().bottom ?? 0),
    bottom: tabbar ? tabbar.offsetHeight : 0,
  }
}

/**
 * Trên màn hẹp, thẻ điểm chọn nằm ngay dưới bản đồ (CSS order) nên chỉ cần cuộn đúng đoạn cần thiết cho
 * thẻ lọt vào khung nhìn: chọn từ marker thì bản đồ chỉ bị đẩy lên một phần (vẫn thấy marker), chọn từ
 * danh sách ở phía dưới thì cuộn mềm lên tới thẻ. Tôn trọng prefers-reduced-motion qua scrollBehavior().
 */
async function revealSelectedCard(): Promise<void> {
  if (!isCompact.value) return
  await nextTick()
  const card = selectedCard.value
  if (!card) return
  const insets = viewportInsets()
  const gap = 8
  const rect = card.getBoundingClientRect()
  const top = insets.top + gap
  const bottom = window.innerHeight - insets.bottom - gap
  if (rect.top >= top - 1 && rect.bottom <= bottom + 1) return
  const delta = rect.top < top ? rect.top - top : rect.bottom - bottom
  window.scrollBy({ top: delta, behavior: scrollBehavior() })
}

function geolocationErrorMessage(error: GeolocationPositionError): string {
  if (error.code === error.PERMISSION_DENIED) {
    return 'Bạn chưa cho phép truy cập vị trí. Hãy bật quyền vị trí cho trang web rồi thử lại.'
  }
  if (error.code === error.TIMEOUT) return 'Hết thời gian xác định vị trí. Vui lòng thử lại.'
  return 'Không xác định được vị trí hiện tại của bạn.'
}

function requestCurrentPosition(): Promise<Coordinate> {
  return new Promise((resolve, reject) => {
    if (!('geolocation' in navigator)) {
      reject(new Error('Trình duyệt không hỗ trợ định vị.'))
      return
    }
    navigator.geolocation.getCurrentPosition(
      (position) =>
        resolve({ latitude: position.coords.latitude, longitude: position.coords.longitude }),
      (error) => reject(new Error(geolocationErrorMessage(error))),
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 60_000 },
    )
  })
}

function emptyNearbyMessage(origin: Coordinate): string {
  const scope = hasNearbyFilters.value || applied.type ? ' phù hợp với bộ lọc' : ''
  const outside = isInsideLamDong(origin) ? '' : 'Bạn đang ở ngoài Lâm Đồng. '
  return `${outside}Không có địa điểm nào${scope} trong bán kính ${radiusKm.value} km quanh bạn.${
    radiusKm.value < RADIUS_OPTIONS_KM[RADIUS_OPTIONS_KM.length - 1] ? ' Hãy thử chọn bán kính lớn hơn.' : ''
  }`
}

/**
 * `report` quyết định có hiện thông báo ở khu "Điểm gần bạn" hay không: khi định vị để chỉ đường,
 * thông báo chỉ nằm cạnh nút "Chỉ đường" (một thông báo duy nhất).
 */
async function loadNearby(origin: Coordinate, report = true): Promise<void> {
  const requestId = ++latestNearbyId
  isLoadingNearby.value = true
  try {
    const response = await getNearbyLocations(origin, {
      radiusKm: radiusKm.value,
      limit: hasNearbyFilters.value ? NEARBY_FETCH_LIMIT : NEARBY_LIMIT,
      type: applied.type || undefined,
      kind: applied.kind,
    })
    if (requestId !== latestNearbyId) return
    nearby.value = response.items
      .filter((item) => matchesNearbyFilters(item, applied))
      .slice(0, NEARBY_LIMIT)
    if (report) locationMessage.value = nearby.value.length ? '' : emptyNearbyMessage(origin)
  } catch (error) {
    if (requestId !== latestNearbyId) return
    nearby.value = []
    if (report) locationMessage.value = getApiErrorMessage(error, 'Không thể tìm điểm gần bạn.')
  } finally {
    if (requestId === latestNearbyId) isLoadingNearby.value = false
  }
}

async function changeRadius(): Promise<void> {
  if (userPosition.value) await loadNearby(userPosition.value)
}

/** Trả về vị trí hoặc null; thông báo lỗi đi vào ô thông báo của nút đã bấm (`target`). */
async function locateUser(target: 'nearby' | 'route' = 'nearby'): Promise<Coordinate | null> {
  isLocating.value = true
  locationMessage.value = ''
  try {
    userPosition.value = await requestCurrentPosition()
    await loadNearby(userPosition.value, target === 'nearby')
    return userPosition.value
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Không xác định được vị trí.'
    if (target === 'route') routeMessage.value = message
    else locationMessage.value = message
    return null
  } finally {
    isLocating.value = false
  }
}

async function showRoute(): Promise<void> {
  if (!selectedFeature.value || !selectedCoordinates.value) return
  const destination = selectedFeature.value.properties.slug
  routeMessage.value = ''
  const origin = userPosition.value ?? (await locateUser('route'))
  if (!origin) return
  isRouting.value = true
  try {
    const result = await getRoute(destination, origin)
    if (selectedSlug.value === destination) routeResult.value = result
  } catch (error) {
    routeResult.value = null
    routeMessage.value = getApiErrorMessage(error, 'Không thể gợi ý tuyến đường lúc này.')
  } finally {
    isRouting.value = false
  }
}

// Lỗi và thông báo nằm trong bảng bên trái: đang thu gọn thì mở lại để người dùng thấy.
watch([errorMessage, contextMessage], ([error, context]) => {
  if (error || context) isPanelCollapsed.value = false
})

// Chọn điểm từ bản đồ mà nhóm của nó đang đóng thì mở nhóm ra.
watch(selectedSlug, () => {
  const type = selectedFeature.value?.properties.type
  if (type) collapsedGroups[type] = false
})

// Esc bỏ chọn điểm (trừ khi đang gõ trong ô nhập/chọn, nơi Esc có nghĩa riêng).
function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Escape' || event.defaultPrevented || !selectedSlug.value) return
  const target = event.target as HTMLElement | null
  if (target?.closest('input, select, textarea')) return
  clearSelection()
}

function onCompactChange(event: MediaQueryListEvent): void {
  isCompact.value = event.matches
}

// Quay lại/tiến tới trong lịch sử hoặc mở liên kết mới: URL là nguồn sự thật cho điểm chọn.
watch(
  () => route.query.diem,
  (value) => {
    const slug = queryText(value)
    if (slug && slug !== selectedSlug.value) {
      selectedSlug.value = slug
      clearRoute()
    } else if (!slug && selectedSlug.value) {
      selectedSlug.value = null
      keepExtras(() => false)
      clearRoute()
    }
  },
  { immediate: true },
)

// Bộ lọc đổi từ phía URL (Back/Forward, liên kết mới): đồng bộ vào ô nhập rồi tải lại.
watch(
  () => JSON.stringify(filtersFromQuery(route.query)),
  () => {
    const next = filtersFromQuery(route.query)
    if (sameFilters(next, applied)) return
    Object.assign(filters, next)
    void applyFilters(false)
  },
)

onMounted(() => {
  document.title = 'Bản đồ số du lịch nông nghiệp | OCOP Lâm Đồng'
  if (typeof window.matchMedia === 'function') {
    compactQuery = window.matchMedia(COMPACT_QUERY)
    isCompact.value = compactQuery.matches
    compactQuery.addEventListener?.('change', onCompactChange)
  }
  window.addEventListener('keydown', onKeydown)
  void loadFilterOptions()
  void loadCategories()
  void loadTours()
  void loadFeatures()
})

// Đo chiều cao thẻ điểm (đổi theo nội dung, ảnh tải xong, xoay màn hình) để đặt thẻ không bị cắt.
watch(selectedCard, (element) => {
  cardObserver?.disconnect()
  cardObserver = null
  cardHeight.value = element?.offsetHeight ?? 0
  cardWidth.value = element?.offsetWidth ?? 0
  if (element && typeof ResizeObserver !== 'undefined') {
    cardObserver = new ResizeObserver(() => {
      cardHeight.value = element.offsetHeight
      cardWidth.value = element.offsetWidth
    })
    cardObserver.observe(element)
  }
})

onBeforeUnmount(() => {
  cardObserver?.disconnect()
  window.removeEventListener('keydown', onKeydown)
  compactQuery?.removeEventListener?.('change', onCompactChange)
})

</script>

<template>
  <main class="map-page" :class="{ 'is-panel-collapsed': isPanelCollapsed }">
    <aside ref="mapPanel" class="map-panel" aria-label="Công cụ bản đồ">
      <header class="panel-header">
        <h1>Bản đồ OCOP Lâm Đồng</h1>
        <p>Tìm nơi tham quan và nơi mua sản phẩm OCOP.</p>
        <p v-if="hasCounts" class="visually-hidden" role="status">{{ mappableCount }} địa điểm đang hiển thị trên bản đồ.</p>
        <p class="panel-notice" role="status" data-test="unmappable-notice">
          <template v-if="unmappableCount">
            {{ unmappableCount }} điểm chưa có tọa độ hợp lệ nên chưa hiển thị trên bản đồ (vẫn có trong danh sách).
          </template>
        </p>
      </header>

      <div class="kind-toggle" role="group" aria-label="Loại địa điểm" data-test="kind-toggle">
        <button
          v-for="option in [
            { value: 'all', label: 'Tất cả', count: kindCounts.all },
            { value: 'attraction', label: 'Du lịch', count: kindCounts.attraction },
            { value: 'shop', label: 'Cơ sở, cửa hàng', count: kindCounts.shop },
          ] as const"
          :key="option.value"
          type="button"
          :aria-pressed="applied.kind === option.value"
          :class="{ active: applied.kind === option.value }"
          :data-kind="option.value"
          @click="selectKind(option.value)"
        >
          <span v-if="option.value !== 'all'" class="kind-swatch" :class="`is-${option.value}`" aria-hidden="true" />
          {{ option.label }} <span v-if="hasCounts" class="kind-count">{{ option.count }}</span>
        </button>
      </div>

      <section
        v-if="productContext || subjectContext || tourDetail"
        class="panel-section context-banner"
        aria-label="Bộ lọc đang áp dụng"
        data-test="context-banner"
      >
        <span class="context-eyebrow">
          {{
            tourDetail
              ? 'Đang xem tuyến tham quan'
              : productContext
                ? 'Đang xem nơi mua và sản xuất'
                : 'Đang xem các điểm của chủ thể'
          }}
        </span>
        <strong v-if="tourDetail">{{ tourDetail.name }}</strong>
        <strong v-else-if="productContext">{{ productContext.name }}</strong>
        <strong v-else-if="subjectContext">{{ subjectContext.name }}</strong>
        <template v-if="tourDetail">
          <span class="context-meta">
            {{ tourDetail.stop_count }} chặng<template v-if="tourDetail.duration_text"> · {{ tourDetail.duration_text }}</template>
          </span>
          <p v-if="tourDetail.description" class="context-meta">{{ tourDetail.description }}</p>
          <p class="context-meta">Đường chấm trên bản đồ chỉ nối các chặng theo thứ tự, không phải đường đi thực tế.</p>
          <ol class="tour-stops" aria-label="Các chặng của tuyến" data-test="tour-stops">
            <li v-for="stop in tourDetail.stops" :key="stop.location.slug">
              <button type="button" :class="{ active: stop.location.slug === selectedSlug }" @click="selectLocation(stop.location.slug)">
                <span class="tour-number" aria-hidden="true">{{ stop.position }}</span>
                <span class="tour-stop-text">
                  <strong>{{ stop.location.name }}</strong>
                  <small>{{ stop.location.type_label }}</small>
                  <small v-if="stop.note">{{ stop.note }}</small>
                </span>
              </button>
            </li>
          </ol>
        </template>
        <span v-if="subjectContext && !productContext" class="context-meta">
          {{ subjectContext.locationCount }} địa điểm · {{ subjectContext.productCount }} sản phẩm OCOP
        </span>
        <div class="context-actions">
          <RouterLink
            v-if="productContext && !tourDetail"
            class="btn btn-outline-success btn-sm"
            :to="{ name: 'product-detail', params: { slug: productContext.slug } }"
          >
            Xem sản phẩm
          </RouterLink>
          <button class="btn btn-sm context-clear" type="button" data-test="clear-context" @click="clearProductFilter">
            Bỏ lọc
          </button>
        </div>
      </section>
      <p v-if="contextMessage" class="panel-section panel-message" role="status" data-test="context-message">
        {{ contextMessage }}
      </p>

      <form class="panel-section filter-form" role="search" @submit.prevent="applyFilters('replace')">
        <label class="visually-hidden" for="map-search">Tìm địa điểm</label>
        <div class="search-row">
          <input
            id="map-search"
            v-model="filters.search"
            class="form-control"
            type="search"
            maxlength="150"
            placeholder="Tìm địa điểm, cửa hàng"
          />
          <button class="btn btn-success" type="submit" :disabled="isLoading" aria-label="Tìm kiếm">
            <AppIcon name="search" :size="16" />
          </button>
        </div>
        <div class="select-row">
          <select v-model="filters.type" class="form-select" aria-label="Lọc theo loại hình" @change="applyFilters('push')">
            <option value="">Mọi loại hình</option>
            <option v-for="option in typeOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
          <select v-model="filters.district" class="form-select" aria-label="Lọc theo địa bàn" @change="applyFilters('push')">
            <option value="">Mọi địa bàn</option>
            <option v-for="district in districtOptions" :key="district" :value="district">{{ district }}</option>
          </select>
        </div>
        <details v-if="categories.length" class="category-filter" :open="Boolean(applied.category)">
          <summary>
            Nhóm sản phẩm
            <span v-if="applied.category" class="category-active">đang lọc</span>
          </summary>
          <div class="category-chips" role="group" aria-label="Có bán sản phẩm thuộc nhóm">
          <button
            v-for="category in categories"
            :key="category.slug"
            type="button"
            class="chip"
            :aria-pressed="applied.category === category.slug"
            data-test="category-chip"
            @click="selectCategory(category.slug)"
          >
            {{ category.name }}
          </button>
          </div>
        </details>
        <button v-if="hasFilters" class="btn-link-reset" type="button" @click="clearFilters">Xóa bộ lọc</button>
      </form>

      <div v-if="errorMessage" class="panel-section alert alert-danger mb-0" role="alert">
        {{ errorMessage }}
        <button class="btn btn-sm btn-outline-danger ms-2" type="button" @click="loadFeatures">Thử lại</button>
      </div>

      <section class="panel-section" aria-labelledby="all-locations-title">
        <div class="section-title-row list-head">
          <h2 id="all-locations-title" ref="allLocationsTitle" tabindex="-1">
            {{ productContext ? 'Nơi có sản phẩm này' : 'Tất cả địa điểm' }}
            <span v-if="hasCounts" class="list-count" role="status" data-test="list-count">{{ features.length }}</span>
          </h2>
          <div class="view-toggle" role="group" aria-label="Kiểu hiển thị danh sách">
            <button type="button" :aria-pressed="viewMode === 'list'" data-test="view-list" @click="viewMode = 'list'">Danh sách</button>
            <button type="button" :aria-pressed="viewMode === 'detail'" data-test="view-detail" @click="viewMode = 'detail'">Chi tiết</button>
          </div>
        </div>
        <p v-if="isLoading" class="panel-hint">Đang tải dữ liệu bản đồ...</p>
        <div v-else-if="!features.length && !errorMessage" class="empty-state">
          <p class="panel-hint">
            {{ hasFilters || applied.kind !== 'all' ? 'Không có địa điểm phù hợp với bộ lọc.' : 'Chưa có địa điểm nào để hiển thị.' }}
          </p>
          <button v-if="hasFilters" class="btn btn-outline-success btn-sm" type="button" @click="clearFilters">
            Xóa bộ lọc
          </button>
          <button v-else-if="applied.kind !== 'all'" class="btn btn-outline-success btn-sm" type="button" @click="selectKind('all')">
            Xem tất cả địa điểm
          </button>
        </div>
        <div v-else class="location-groups">
          <section v-for="group in groupedLocations" :key="group.type" class="location-group">
            <h3>
              <button
                type="button"
                class="group-toggle"
                :aria-expanded="!collapsedGroups[group.type]"
                :aria-controls="`location-group-${group.type}`"
                data-test="group-toggle"
                @click="collapsedGroups[group.type] = !collapsedGroups[group.type]"
              >
                <i
                  class="type-dot"
                  :class="{ 'is-shop': featureKind(group.items[0]) === 'shop' }"
                  :style="{ background: locationTypeStyle(group.items[0].properties.type).color }"
                  aria-hidden="true"
                />
                <span class="group-label">{{ group.label }}</span>
                <span class="group-count">{{ group.items.length }}</span>
                <span class="group-chevron" aria-hidden="true" />
              </button>
            </h3>
            <ul
              v-show="!collapsedGroups[group.type]"
              :id="`location-group-${group.type}`"
              class="location-list"
              :class="{ 'is-detail': viewMode === 'detail' }"
            >
              <li v-for="feature in group.items" :key="feature.properties.slug">
                <button
                  type="button"
                  :class="{ active: feature.properties.slug === selectedSlug }"
                  @click="selectLocation(feature.properties.slug)"
                >
                  <img
                    v-if="feature.properties.primary_image_url"
                    class="location-thumb"
                    :src="feature.properties.primary_image_url"
                    alt=""
                    loading="lazy"
                  />
                  <i
                    v-else
                    class="type-dot"
                    :class="{ 'is-shop': featureKind(feature) === 'shop' }"
                    :style="{ background: locationTypeStyle(feature.properties.type).color }"
                    aria-hidden="true"
                  />
                  <span class="location-text">
                    <strong>{{ feature.properties.name }}</strong>
                    <small>
                      {{ feature.properties.type_label }} · {{ feature.properties.district }}
                      <template v-if="feature.properties.products?.length"> · {{ feature.properties.products.length }} sản phẩm OCOP</template>
                    </small>
                    <span v-if="productContext && linkedProductRole(feature)" class="role-badge" data-test="role-badge">
                      {{ productRoleLabel(linkedProductRole(feature)) }}
                    </span>
                    <template v-if="viewMode === 'detail'">
                      <span class="location-address">{{ feature.properties.address }}</span>
                      <span v-if="feature.properties.opening_hours" class="location-meta">Mở cửa {{ feature.properties.opening_hours }}</span>
                      <span v-if="feature.properties.description" class="location-desc">{{ feature.properties.description }}</span>
                      <span v-if="feature.properties.services?.length" class="location-meta">
                        {{ feature.properties.services.slice(0, 3).join(' · ') }}
                      </span>
                    </template>
                  </span>
                </button>
              </li>
            </ul>
          </section>
        </div>
      </section>

      <section v-if="tours.length && !tourDetail" class="panel-section tour-list" aria-labelledby="tour-list-title" data-test="tour-list">
        <h2 id="tour-list-title">Tuyến tham quan</h2>
        <p class="panel-hint">Chọn một tuyến để xem các chặng theo thứ tự trên bản đồ.</p>
        <ul>
          <li v-for="tour in tours" :key="tour.slug">
            <button type="button" data-test="tour-item" @click="selectTour(tour.slug)">
              <strong>{{ tour.name }}</strong>
              <small>
                {{ tour.stop_count }} chặng<template v-if="tour.duration_text"> · {{ tour.duration_text }}</template>
              </small>
            </button>
          </li>
        </ul>
      </section>

      <MapLegend :features="mappable" :active-type="applied.type" @select="selectLegendType" />

      <section class="panel-section" aria-labelledby="nearby-title">
        <div class="section-title-row">
          <h2 id="nearby-title" ref="nearbyTitle">Điểm gần bạn</h2>
          <button class="btn btn-sm btn-outline-success" type="button" :disabled="isLocating" @click="locateUser('nearby')">
            <AppIcon name="navigation" :size="14" />
            {{ isLocating ? 'Đang định vị...' : userPosition ? 'Cập nhật vị trí' : 'Định vị tôi' }}
          </button>
        </div>
        <div class="radius-row">
          <label for="nearby-radius">Bán kính tìm</label>
          <select id="nearby-radius" v-model.number="radiusKm" class="form-select form-select-sm" @change="changeRadius">
            <option v-for="option in RADIUS_OPTIONS_KM" :key="option" :value="option">{{ option }} km</option>
          </select>
        </div>
        <p v-if="locationMessage" class="panel-message" role="status">{{ locationMessage }}</p>
        <p v-else-if="!userPosition" class="panel-hint">
          Cho phép truy cập vị trí để tìm địa điểm gần nhất trong bán kính {{ radiusKm }} km.
        </p>
        <p v-if="isLoadingNearby" class="panel-hint">Đang tìm điểm gần nhất...</p>
        <ol v-else-if="nearby.length" class="nearby-list">
          <li v-for="item in nearby" :key="item.id">
            <button type="button" :class="{ active: item.slug === selectedSlug }" @click="selectNearby(item)">
              <span>
                <strong>{{ item.name }}</strong>
                <small>{{ item.type_label }} · {{ item.district }}</small>
              </span>
              <em>{{ formatDistance(item.distance_m) }}</em>
            </button>
          </li>
        </ol>
      </section>

      <p class="panel-note">
        Dữ liệu điểm đến mang tính tham khảo. Tuyến đường do dịch vụ chỉ đường gợi ý (dữ liệu OpenStreetMap).
      </p>
    </aside>

    <section class="map-canvas" aria-label="Bản đồ">
      <div class="map-stage">
        <LeafletMap
          ref="leafletMap"
          :features="displayFeatures"
          :selected-slug="selectedSlug"
          :user-position="userPosition"
          :route="routeLine"
          :links="productLinks"
          @select="selectLocation"
          @selected-position="selectedMarkerPosition = $event"
        />
        <div class="map-tools" role="group" aria-label="Điều khiển bản đồ">
          <RouterLink
            v-if="canAddLocation"
            :to="{ name: 'subject-location-create' }"
            class="map-add-location"
            aria-label="Thêm địa điểm"
            title="Thêm địa điểm"
            data-test="map-add-location"
          >
            <AppIcon name="plus" :size="18" />
          </RouterLink>
          <button
            v-if="!isCompact"
            ref="panelToggle"
            type="button"
            :aria-expanded="!isPanelCollapsed"
            :aria-label="isPanelCollapsed ? 'Mở bảng danh sách' : 'Thu gọn bảng danh sách'"
            :title="isPanelCollapsed ? 'Mở bảng danh sách' : 'Thu gọn bảng danh sách'"
            data-test="panel-toggle"
            @click="isPanelCollapsed = !isPanelCollapsed"
          >
            <AppIcon :name="isPanelCollapsed ? 'chevronRight' : 'chevronLeft'" :size="18" />
          </button>
          <button
            type="button"
            aria-label="Vị trí của tôi"
            title="Vị trí của tôi"
            :disabled="isLocating"
            data-test="map-locate"
            @click="locateFromMap"
          >
            <AppIcon name="navigation" :size="18" />
          </button>
          <button
            type="button"
            aria-label="Xem toàn bộ các điểm"
            title="Xem toàn bộ các điểm"
            data-test="map-reset"
            @click="leafletMap?.resetView()"
          >
            <AppIcon name="map" :size="18" />
          </button>
        </div>
      </div>
      <section
        v-if="selectedFeature"
        ref="selectedCard"
        class="map-info-overlay"
        :class="`placement-${mapInfoPlacement}`"
        :style="mapInfoStyle"
        aria-labelledby="map-selected-title"
        aria-live="polite"
      >
        <div class="map-info-head">
          <span
            class="type-badge"
            :style="{
              '--type-color': locationTypeStyle(selectedFeature.properties.type).color,
              '--type-on': locationTypeStyle(selectedFeature.properties.type).onColor,
            }"
          >
            {{ selectedFeature.properties.type_label }}
          </span>
          <button class="close-button" type="button" aria-label="Bỏ chọn điểm" @click="closeSelection">
            <AppIcon name="close" :size="13" />
          </button>
        </div>
        <div class="map-info-content">
          <img
            v-if="selectedHasOwnImage"
            class="map-info-image"
            :src="selectedFeature.properties.primary_image_url!"
            :alt="selectedFeature.properties.name"
            @error="selectedImageFailed = true"
          />
          <div class="map-info-body">
            <h2 id="map-selected-title">{{ selectedFeature.properties.name }}</h2>
            <p class="selected-address">
              <AppIcon name="map-pin" :size="13" /> {{ selectedFeature.properties.address }}
            </p>
            <p v-if="isOutsideFilter" class="panel-hint selected-note" data-test="outside-filter">
              Điểm này không thuộc bộ lọc hiện tại nhưng vẫn được hiển thị để bạn xem.
            </p>
            <p v-if="!selectedCoordinates" class="panel-hint selected-note" data-test="no-coordinates">
              Điểm này chưa có tọa độ hợp lệ nên chưa hiển thị trên bản đồ và chưa thể chỉ đường.
            </p>
            <p v-if="selectedFeature.properties.subject" class="map-info-subject">
              Chủ thể:
              <RouterLink
                :to="{ name: 'map', query: { subject: String(selectedFeature.properties.subject.id) } }"
                data-test="subject-link"
              >
                {{ selectedFeature.properties.subject.name }}
              </RouterLink>
            </p>
            <p v-if="selectedMeta" class="map-info-meta">{{ selectedMeta }}</p>
            <ul class="map-info-contact" aria-label="Thông tin liên hệ">
              <li v-if="selectedFeature.properties.contact_phone">
                <AppIcon name="phone" :size="13" />
                <a v-if="telephoneHref(selectedFeature.properties.contact_phone)" :href="telephoneHref(selectedFeature.properties.contact_phone)!">
                  {{ selectedFeature.properties.contact_phone }}
                </a>
                <span v-else>{{ selectedFeature.properties.contact_phone }}</span>
              </li>
              <li v-if="safeExternalUrl(selectedFeature.properties.website)">
                <AppIcon name="map" :size="13" />
                <a :href="safeExternalUrl(selectedFeature.properties.website)!" target="_blank" rel="noopener noreferrer">Trang web của đơn vị</a>
              </li>
              <li v-if="featureKind(selectedFeature) === 'attraction' && selectedFeature.properties.ticket_price !== null">
                <AppIcon name="award" :size="13" /> Vé: {{ formatTicketPrice(selectedFeature.properties.ticket_price) }}
              </li>
            </ul>
            <p v-if="selectedFeature.properties.description" class="map-info-description">
              {{ selectedFeature.properties.description }}
            </p>
            <ul v-if="selectedProductCategories.length" class="map-info-categories" aria-label="Danh mục sản phẩm">
              <li v-for="category in selectedProductCategories" :key="category.slug">{{ category.name }}</li>
            </ul>
            <ul v-if="selectedFeature.properties.services?.length" class="map-info-services" aria-label="Dịch vụ">
              <li v-for="service in selectedFeature.properties.services.slice(0, 4)" :key="service">{{ service }}</li>
            </ul>
            <ul v-if="selectedFeature.properties.products?.length" class="map-info-products" aria-label="Sản phẩm OCOP tại điểm">
              <li v-for="product in selectedFeature.properties.products.slice(0, 5)" :key="product.id">
                <img v-if="product.primary_image_url" :src="product.primary_image_url" :alt="`Ảnh ${product.name}`" loading="lazy" />
                <span>
                  <RouterLink class="map-info-product-link" :to="{ name: 'product-detail', params: { slug: product.slug } }">
                    <strong>{{ product.name }}</strong>
                    <small>OCOP {{ product.star }} sao · {{ productRoleLabel(product.role) }}</small>
                  </RouterLink>
                  <RouterLink
                    v-if="product.slug !== applied.product"
                    class="product-where"
                    :to="{ name: 'map', query: { product: product.slug } }"
                    data-test="product-where"
                  >
                    Xem nơi mua và sản xuất
                  </RouterLink>
                </span>
              </li>
            </ul>
          </div>
        </div>
        <div class="map-info-footer">
          <p v-if="routeIntent && !routeResult" class="panel-hint selected-note" data-test="route-intent" role="status">
            Điểm đến đã chọn. Bấm “Lấy vị trí &amp; chỉ đường” để xác nhận dùng vị trí hiện tại và tìm tuyến đường.
          </p>
          <div v-if="routeResult" class="route-summary" role="status">
            <strong>{{ formatDistance(routeResult.distance_m) }}</strong>
            <span>khoảng {{ formatDuration(routeResult.duration_s) }} lái xe</span>
            <button class="btn-link-reset" type="button" @click="clearRoute">Ẩn tuyến</button>
          </div>
          <div class="map-info-actions">
            <button
              v-if="selectedCoordinates"
              class="btn btn-success"
              type="button"
              :disabled="isRouting || isLocating"
              @click="showRoute"
            >
              <AppIcon name="navigation" :size="15" />
              {{ isRouting ? 'Đang tìm đường...' : routeIntent ? 'Lấy vị trí & chỉ đường' : 'Chỉ đường' }}
            </button>
            <RouterLink
              class="btn btn-outline-success"
              :to="{ name: 'location-detail', params: { slug: selectedFeature.properties.slug } }"
            >
              Xem chi tiết
            </RouterLink>
          </div>
          <p v-if="routeMessage" class="panel-message" role="alert">{{ routeMessage }}</p>
          <a v-if="selectedCoordinates" class="external-directions" :href="directionsUrl" target="_blank" rel="noopener noreferrer">
            Mở chỉ đường bằng Google Maps
          </a>
        </div>
      </section>
    </section>
  </main>
</template>

<style scoped>
.map-page {
  display: grid;
  min-height: calc(100vh - 4.5rem);
  background: var(--ocop-surface);
}

.map-panel {
  display: flex;
  flex-direction: column;
  gap: var(--ocop-space-3);
  padding: var(--ocop-space-4);
  background: var(--ocop-surface);
}

.panel-header h1 {
  margin: var(--ocop-space-1) 0;
  color: var(--ocop-primary-950);
  font-size: var(--ocop-font-size-title-md);
  font-weight: var(--ocop-font-weight-semibold);
}

.panel-notice {
  margin: var(--ocop-space-1) 0 0;
  color: var(--ocop-warning);
  font-size: var(--ocop-font-size-small);
}

.panel-notice:empty {
  display: none;
}

.panel-header p,
.panel-hint,
.panel-note {
  margin: 0;
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-small);
}

.panel-section {
  padding: 14px;
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-md);
  background: var(--ocop-card);
}

.panel-section h2 {
  margin: 0;
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-body-lg);
  font-weight: var(--ocop-font-weight-semibold);
}

.filter-form {
  display: grid;
  gap: var(--ocop-space-2);
}

.search-row,
.select-row {
  display: flex;
  gap: var(--ocop-space-2);
}

.search-row .form-control,
.search-row .btn,
.select-row .form-select {
  min-height: 44px;
}

.search-row .btn {
  min-width: 44px;
}

/* Nút đang khóa giữ màu chủ đạo (mờ đi), không nhảy sang xanh lá mặc định của Bootstrap. */
.search-row .btn:disabled {
  --bs-btn-disabled-bg: var(--ocop-primary-700);
  --bs-btn-disabled-border-color: var(--ocop-primary-700);
}

.alert .btn {
  min-height: 44px;
}

.select-row .form-select {
  min-width: 0;
}

.section-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--ocop-space-2);
  margin-bottom: var(--ocop-space-2);
}

.section-title-row .btn {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  gap: 5px;
}

.list-head {
  flex-wrap: nowrap;
}

.list-head h2 {
  white-space: nowrap;
}

.list-head .view-toggle button {
  padding-inline: var(--ocop-space-2);
}

.radius-row {
  display: flex;
  align-items: center;
  gap: var(--ocop-space-2);
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-small);
}

.radius-row label {
  flex: 0 0 auto;
  font-weight: var(--ocop-font-weight-semibold);
}

.radius-row .form-select {
  width: auto;
  min-height: 44px;
}

.empty-state {
  display: grid;
  justify-items: start;
  gap: var(--ocop-space-2);
}

.selected-note {
  margin: 0 0 var(--ocop-space-2);
}

.panel-message {
  margin: var(--ocop-space-2) 0 0;
  color: var(--ocop-warning);
  font-size: var(--ocop-font-size-small);
}

.btn-link-reset {
  min-height: 44px;
  justify-self: start;
  padding: 0 var(--ocop-space-1);
  border: 0;
  background: transparent;
  color: var(--ocop-primary-700);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
}

.nearby-list,
.location-list {
  display: grid;
  gap: 6px;
  margin: var(--ocop-space-2) 0 0;
  padding: 0;
  list-style: none;
}

.nearby-list button,
.location-list button {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: var(--ocop-space-2) 10px;
  border: 1px solid transparent;
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-surface-subtle);
  color: var(--ocop-navy);
  text-align: left;
}

.location-list button {
  justify-content: flex-start;
}

.nearby-list button:hover,
.location-list button:hover,
.nearby-list button.active,
.location-list button.active {
  border-color: var(--ocop-mint-border);
  background: var(--ocop-mint-soft);
}

.nearby-list strong,
.location-list strong {
  display: block;
  font-size: var(--ocop-font-size-small);
}

.nearby-list small,
.location-list small {
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-caption);
}

.nearby-list em {
  flex: 0 0 auto;
  color: var(--ocop-primary-700);
  font-size: var(--ocop-font-size-small);
  font-style: normal;
  font-weight: var(--ocop-font-weight-semibold);
}

.location-groups {
  display: grid;
  gap: var(--ocop-space-2);
  margin-top: var(--ocop-space-2);
}

.location-group h3 {
  margin: 0;
}

.location-group .location-list {
  margin-top: var(--ocop-space-1);
}

.group-toggle {
  display: flex;
  width: 100%;
  min-height: 44px;
  align-items: center;
  gap: var(--ocop-space-2);
  padding: 0 var(--ocop-space-2);
  border: 0;
  border-bottom: 1px solid var(--ocop-border);
  background: transparent;
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
  text-align: left;
}

.group-label {
  flex: 1 1 auto;
  min-width: 0;
}

.group-count {
  color: var(--ocop-text-muted);
}

.group-chevron {
  width: 8px;
  height: 8px;
  flex: 0 0 auto;
  border-right: 2px solid currentcolor;
  border-bottom: 2px solid currentcolor;
  transform: rotate(45deg);
}

.group-toggle[aria-expanded='true'] .group-chevron {
  transform: rotate(-135deg);
}

.type-dot {
  width: 10px;
  height: 10px;
  flex: 0 0 auto;
  border-radius: 50%;
}

.location-thumb {
  width: 44px;
  height: 36px;
  flex: 0 0 auto;
  border-radius: var(--ocop-radius-xs);
  object-fit: cover;
}

.map-info-overlay {
  position: absolute;
  z-index: 1100;
  top: var(--ocop-space-6);
  left: var(--ocop-space-6);
  width: min(360px, calc(100% - var(--ocop-space-12)));
  display: flex;
  max-height: calc(100% - var(--ocop-space-12));
  flex-direction: column;
  overflow: hidden;
  box-shadow: var(--ocop-shadow-overlay);
  transform-origin: center;
}

.map-info-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--ocop-space-2);
  padding: var(--ocop-space-3);
  border-bottom: 1px solid var(--ocop-border);
  background: var(--ocop-card);
}

.map-info-head {
  flex: none;
}

.map-info-content {
  min-height: 0;
  overflow-y: auto;
  background: var(--ocop-card);
}

.map-info-footer {
  flex: none;
  padding: var(--ocop-space-2) var(--ocop-space-3) var(--ocop-space-3);
  border-top: 1px solid var(--ocop-border);
  background: var(--ocop-card);
}

.map-info-image {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 7;
  object-fit: cover;
}

.map-info-body {
  min-width: 0;
  padding: var(--ocop-space-3);
}

.map-info-body h2 {
  margin: 0;
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-title-sm);
  line-height: 1.3;
}

.map-info-body .selected-address {
  margin: var(--ocop-space-2) 0;
}

.map-info-subject,
.map-info-meta {
  margin: 0;
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-caption);
}

.map-info-description {
  display: -webkit-box;
  margin: var(--ocop-space-2) 0 0;
  overflow: hidden;
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-caption);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.map-info-services,
.map-info-categories {
  display: flex;
  flex-wrap: wrap;
  gap: var(--ocop-space-1);
  margin: var(--ocop-space-2) 0 0;
  padding: 0;
  list-style: none;
}

.map-info-services li,
.map-info-categories li {
  padding: 3px 8px;
  border-radius: var(--ocop-radius-pill);
  background: var(--ocop-mint-soft);
  color: var(--ocop-primary-900);
  font-size: var(--ocop-font-size-caption);
}

.map-info-categories li {
  max-width: 100%;
  overflow-wrap: anywhere;
}

.map-info-products {
  display: grid;
  gap: var(--ocop-space-1);
  margin: var(--ocop-space-2) 0 0;
  padding: 0;
  list-style: none;
}

.map-info-products li {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: var(--ocop-space-2);
  padding: 5px 0;
  border-top: 1px solid var(--ocop-border);
}

.map-info-products img {
  width: 32px;
  height: 32px;
  flex: 0 0 auto;
  border-radius: var(--ocop-radius-xs);
  object-fit: cover;
}

.map-info-products span {
  display: grid;
  min-width: 0;
  gap: 2px;
}

.map-info-products strong,
.map-info-products small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.map-info-products strong {
  color: var(--ocop-primary-900);
  font-size: var(--ocop-font-size-caption);
}

.map-info-products small {
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-caption);
}

.map-info-subject {
  color: var(--ocop-primary-900);
  font-weight: var(--ocop-font-weight-semibold);
}

.map-info-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--ocop-space-2);
}

.map-info-actions .btn {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  gap: 5px;
  padding-inline: var(--ocop-space-3);
}

.type-badge {
  padding: var(--ocop-space-1) 9px;
  border-radius: var(--ocop-radius-pill);
  background: var(--type-color, var(--ocop-primary-700));
  color: var(--type-on, var(--ocop-white));
  font-size: var(--ocop-font-size-caption);
  font-weight: var(--ocop-font-weight-semibold);
}

.kind-toggle {
  display: flex;
  gap: var(--ocop-space-1);
  padding: var(--ocop-space-1);
  border-radius: var(--ocop-radius-md);
  background: var(--ocop-surface-muted);
}

.kind-toggle button {
  display: inline-flex;
  min-height: 44px;
  min-width: 0;
  flex: 1 1 0;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 0 var(--ocop-space-1);
  border: 0;
  border-radius: var(--ocop-radius-sm);
  background: transparent;
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
  white-space: nowrap;
}

.kind-toggle button.active {
  background: var(--ocop-card);
  box-shadow: var(--ocop-shadow-sm);
  color: var(--ocop-navy);
  font-weight: var(--ocop-font-weight-semibold);
}

.kind-count {
  color: var(--ocop-text-muted);
  font-weight: var(--ocop-font-weight-semibold);
}

.kind-swatch {
  width: 14px;
  height: 14px;
  flex: 0 0 auto;
  border-radius: 50%;
  background: var(--ocop-primary-700);
}

.kind-swatch.is-shop {
  border-radius: var(--ocop-radius-xs);
  background: var(--ocop-daquy-400);
}

.context-banner {
  display: grid;
  gap: var(--ocop-space-2);
  border: 2px solid var(--ocop-daquy-500);
  background: var(--ocop-daquy-50);
}

.context-eyebrow {
  color: var(--ocop-daquy-700);
  font-size: var(--ocop-font-size-caption);
  font-weight: var(--ocop-font-weight-semibold);
}

.context-banner strong {
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-body-lg);
}

.context-meta {
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-small);
}

.tour-list h2 {
  margin-bottom: var(--ocop-space-2);
}

.tour-list ul,
.tour-stops {
  display: grid;
  gap: var(--ocop-space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.tour-list button,
.tour-stops button {
  display: flex;
  width: 100%;
  min-height: 44px;
  align-items: flex-start;
  gap: var(--ocop-space-2);
  padding: var(--ocop-space-2) var(--ocop-space-3);
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-card);
  color: var(--ocop-navy);
  text-align: left;
}

.tour-list button {
  flex-direction: column;
  gap: 2px;
}

.tour-list .panel-hint {
  margin-bottom: var(--ocop-space-2);
}

.tour-list ul {
  max-height: 220px;
  overflow-y: auto;
}

.tour-list small,
.tour-stop-text small {
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-caption);
}

.tour-stops button.active {
  border-color: var(--ocop-primary-700);
  background: var(--ocop-mint-soft);
}

.tour-number {
  display: grid;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 50%;
  background: var(--ocop-mist-900);
  color: var(--ocop-white);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
}

.tour-stop-text {
  display: grid;
  min-width: 0;
  gap: 2px;
}

.context-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--ocop-space-2);
}

.context-actions .btn {
  min-height: 44px;
  display: inline-flex;
  align-items: center;
}

.category-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--ocop-space-2);
}

.chips-label {
  width: 100%;
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-caption);
  font-weight: var(--ocop-font-weight-semibold);
}

.chip {
  min-height: 44px;
  padding: 0 var(--ocop-space-3);
  border: 1px solid var(--ocop-border);
  border-radius: var(--ocop-radius-pill);
  background: var(--ocop-card);
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
}

.chip[aria-pressed='true'] {
  border-color: var(--ocop-daquy-500);
  background: var(--ocop-daquy-100);
  font-weight: var(--ocop-font-weight-semibold);
}

.list-count {
  margin-left: var(--ocop-space-1);
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
}

.view-toggle {
  display: flex;
  overflow: hidden;
  border: 1px solid var(--ocop-mist-300);
  border-radius: var(--ocop-radius-sm);
}

.view-toggle button {
  min-height: 44px;
  padding: 0 var(--ocop-space-3);
  white-space: nowrap;
  border: 0;
  background: var(--ocop-card);
  color: var(--ocop-mist-900);
  font-size: var(--ocop-font-size-caption);
  font-weight: var(--ocop-font-weight-semibold);
}

.view-toggle button[aria-pressed='true'] {
  background: var(--ocop-mist-900);
  color: var(--ocop-white);
  font-weight: var(--ocop-font-weight-semibold);
}

.type-dot.is-shop {
  border-radius: 3px;
}

.location-list.is-detail button {
  align-items: flex-start;
}

.location-text {
  display: grid;
  min-width: 0;
  gap: 2px;
}

.role-badge {
  justify-self: start;
  padding: 2px var(--ocop-space-2);
  border-radius: var(--ocop-radius-pill);
  background: var(--ocop-daquy-100);
  color: var(--ocop-daquy-800);
  font-size: var(--ocop-font-size-caption);
  font-weight: var(--ocop-font-weight-semibold);
}

.location-address,
.location-meta,
.location-desc {
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-caption);
}

.location-desc {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.map-info-contact {
  display: grid;
  gap: 2px;
  margin: var(--ocop-space-2) 0 0;
  padding: 0;
  color: var(--ocop-text-muted);
  font-size: var(--ocop-font-size-caption);
  list-style: none;
}

.map-info-contact li {
  display: flex;
  min-height: 24px;
  align-items: center;
  gap: 6px;
}

.map-info-contact a {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
}

.map-info-contact a,
.map-info-subject a,
.product-where {
  color: var(--ocop-primary-700);
  font-weight: var(--ocop-font-weight-semibold);
}

.map-info-products .map-info-product-link {
  display: grid;
  min-width: 0;
  min-height: 44px;
  align-content: center;
}

.product-where {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  font-size: var(--ocop-font-size-caption);
}

.context-clear {
  border: 1px solid var(--ocop-mist-700);
  background: var(--ocop-card);
  color: var(--ocop-mist-900);
  font-weight: var(--ocop-font-weight-semibold);
}

.category-filter summary::after {
  width: 8px;
  height: 8px;
  flex: 0 0 auto;
  border-right: 2px solid currentcolor;
  border-bottom: 2px solid currentcolor;
  content: '';
  transform: rotate(45deg);
  transition: transform var(--ocop-duration-fast);
}

.category-filter[open] summary::after {
  transform: rotate(-135deg);
}

.category-filter summary {
  list-style: none;
  display: flex;
  min-height: 44px;
  align-items: center;
  justify-content: space-between;
  color: var(--ocop-navy);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
  cursor: pointer;
}

.category-active {
  padding: 2px var(--ocop-space-2);
  border-radius: var(--ocop-radius-pill);
  background: var(--ocop-daquy-100);
  color: var(--ocop-daquy-800);
  font-size: var(--ocop-font-size-caption);
}

.category-filter .category-chips {
  padding-top: var(--ocop-space-1);
}

.close-button {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  border: 1px solid var(--ocop-border);
  border-radius: 50%;
  background: var(--ocop-card);
}

.selected-address {
  margin: 6px 0 10px;
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-small);
}

.route-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--ocop-space-2);
  margin-bottom: var(--ocop-space-2);
  padding: var(--ocop-space-1) var(--ocop-space-3);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-mint-soft);
}

.route-summary strong {
  color: var(--ocop-primary-900);
  font-size: var(--ocop-font-size-title-sm);
}

.route-summary span {
  color: var(--ocop-slate);
  font-size: var(--ocop-font-size-small);
}

.external-directions {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  color: var(--ocop-primary-700);
  font-size: var(--ocop-font-size-small);
  font-weight: var(--ocop-font-weight-semibold);
}

.map-canvas {
  position: relative;
  /* Giữ các z-index của Leaflet (tới 1000) trong khung bản đồ: không đè lên header dính khi cuộn. */
  isolation: isolate;
  height: 62vh;
  min-height: 420px;
  order: -1;
}

.map-stage {
  position: relative;
  height: 100%;
}

/* Góc dưới trái: thẻ điểm luôn chừa cột này nên hai thứ không đè nhau. */
.map-tools {
  position: absolute;
  z-index: 1000;
  bottom: var(--ocop-space-3);
  left: var(--ocop-space-3);
  display: grid;
  gap: var(--ocop-space-2);
}

.map-tools button,
.map-tools .map-add-location {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  padding: 0;
  border: 1px solid var(--ocop-border-strong);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-card);
  box-shadow: var(--ocop-shadow-sm);
  color: var(--ocop-navy);
}

.map-tools button:hover,
.map-tools .map-add-location:hover {
  background: var(--ocop-surface-muted);
}

.map-tools button:focus-visible,
.map-tools .map-add-location:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--ocop-primary-500) 60%, transparent);
  outline-offset: 2px;
}

@media (max-width: 991.98px) {
  .map-canvas {
    height: auto;
    min-height: 0;
  }

  .map-stage {
    height: 62vh;
    min-height: 420px;
  }

  /* Thẻ nằm ngay dưới bản đồ, không đè lên: đủ cao để đọc, nút ở chân thẻ luôn thấy. */
  .map-info-overlay {
    position: static;
    width: auto;
    max-height: 60vh;
    max-height: 60dvh;
    margin: var(--ocop-space-3) var(--ocop-space-4) 0;
    border: 1px solid var(--ocop-border);
    border-radius: var(--ocop-radius-md);
  }

  /* Khung bản đồ trên điện thoại thấp: nhường chỗ cho chữ, ảnh xem ở trang chi tiết. */
  .map-info-image {
    display: none;
  }

  /* Ưu tiên thông tin cần ngay: mô tả dài và dịch vụ xem ở trang chi tiết. */
  .map-info-description,
  .map-info-services {
    display: none;
  }

  .map-info-actions {
    flex-wrap: nowrap;
  }

  .map-info-actions .btn {
    flex: 1 1 0;
    justify-content: center;
    padding-inline: var(--ocop-space-2);
    white-space: nowrap;
  }
}

@media (min-width: 992px) {
  .map-page {
    grid-template-columns: 380px minmax(0, 1fr);
    /* Thanh thông báo (2rem) và đầu trang (4.5rem) nằm trên bản đồ: trừ cả hai để đáy bản đồ và danh sách
       không bị đẩy ra ngoài màn hình (trước đây thiếu 2rem nên phải cuộn trang mới thấy chú thích bản quyền). */
    height: calc(100vh - 6.5rem);
    height: calc(100dvh - 6.5rem);
    min-height: 560px;
  }

  .map-page.is-panel-collapsed {
    grid-template-columns: minmax(0, 1fr);
  }

  .map-page.is-panel-collapsed .map-panel {
    display: none;
  }

  .map-panel {
    overflow-y: auto;
    border-right: 1px solid var(--ocop-border);
  }

  .map-canvas {
    height: 100%;
    order: 0;
  }
}
</style>
