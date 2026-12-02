<script setup lang="ts">
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import 'leaflet.markercluster/dist/MarkerCluster.css'
import 'leaflet.markercluster/dist/MarkerCluster.Default.css'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import type { Coordinate, MapFeature } from '@/types/location'
import {
  countMapProductCategories,
  featureKind,
  hasValidCoordinates,
  isInsideLamDong,
  locationTypeStyle,
  uniqueProductCategories,
} from '@/utils/location'
import { prefersReducedMotion } from '@/utils/motion'

const props = withDefaults(
  defineProps<{
    features: MapFeature[]
    selectedSlug?: string | null
    userPosition?: Coordinate | null
    /** Tọa độ tuyến đường theo thứ tự GeoJSON [kinh độ, vĩ độ]. */
    route?: Array<[number, number]> | null
    /** Đường nét đứt nối các cặp điểm (vd. nơi sản xuất → nơi bán), mỗi cặp là hai slug. */
    links?: Array<[string, string]>
    cluster?: boolean
    initialZoom?: number
    label?: string
  }>(),
  {
    selectedSlug: null,
    userPosition: null,
    route: null,
    links: () => [],
    cluster: true,
    initialZoom: 9,
    label: 'Bản đồ số điểm du lịch nông nghiệp Lâm Đồng',
  },
)

interface MarkerPosition {
  slug: string
  x: number
  y: number
  width: number
  height: number
}

const emit = defineEmits<{
  select: [slug: string]
  'selected-position': [position: MarkerPosition]
}>()

const LAM_DONG_CENTER: L.LatLngTuple = [11.9404, 108.4583]
const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'

interface TileProvider {
  url: string
  attribution: string
  subdomains: string
}

// Nguồn ảnh nền theo thứ tự ưu tiên, đều là dữ liệu OpenStreetMap và không cần API key.
// CARTO đã bị bỏ: từ 2026 CARTO trả ảnh có chữ "API KEY REQUIRED" (vẫn là mã 200 nên không
// tự chuyển nguồn được). Nếu mạng chặn tile.openstreetmap.org thì tự chuyển sang bản
// OSM Humanitarian; cần nguồn khác (có key) thì khai báo VITE_MAP_TILE_URL trong frontend/.env.
const TILE_PROVIDERS: TileProvider[] = [
  ...(import.meta.env.VITE_MAP_TILE_URL
    ? [{ url: import.meta.env.VITE_MAP_TILE_URL, attribution: OSM_ATTRIBUTION, subdomains: 'abc' }]
    : []),
  {
    url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: OSM_ATTRIBUTION,
    subdomains: 'abc',
  },
  {
    url: 'https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png',
    attribution: `${OSM_ATTRIBUTION}, bản đồ nền <a href="https://www.hotosm.org/">Humanitarian OpenStreetMap Team</a>`,
    subdomains: 'abc',
  },
]
const TILE_ERRORS_BEFORE_FALLBACK = 3

const container = ref<HTMLDivElement | null>(null)
const loadError = ref('')

let map: L.Map | null = null
let markerLayer: L.LayerGroup | null = null
let userLayer: L.LayerGroup | null = null
let routeLayer: L.Polyline | null = null
let linkLayer: L.LayerGroup | null = null
let tileLayer: L.TileLayer | null = null
let resizeObserver: ResizeObserver | null = null
let isUnmounted = false
const markers = new Map<string, L.Marker>()
const featuresBySlug = new Map<string, MapFeature>()
const clusterLayers = new Map<string, L.MarkerClusterGroup>()
let featureByMarker = new WeakMap<L.Marker, MapFeature>()

let pendingFocus: (() => void) | null = null

/** Chỉ bay mượt khi người dùng không chọn giảm chuyển động và khung có kích thước thật (jsdom là 0x0). */
function canAnimateMap(): boolean {
  if (!map || prefersReducedMotion()) return false
  const size = map.getSize()
  return size.x > 0 && size.y > 0
}

/** Hủy việc đang chờ bay xong, để lần di chuyển khác (tuyến đường, toàn cảnh) không bị kéo ngược lại. */
function cancelPendingFocus(): void {
  if (map && pendingFocus) map.off('moveend', pendingFocus)
  pendingFocus = null
}

function moveToBounds(bounds: L.LatLngBounds, options: L.FitBoundsOptions): void {
  if (!map) return
  if (canAnimateMap()) map.flyToBounds(bounds, { ...options, duration: 0.85 })
  else map.fitBounds(bounds, options)
}

/**
 * DivIcon có nhãn đọc được: Leaflet chỉ đặt role="button" và tabindex cho phần tử icon, nên
 * aria-label/title được gắn mỗi lần Leaflet tạo lại phần tử (thêm vào bản đồ, tách cụm...).
 */
function labelledDivIcon(options: L.DivIconOptions, label: string): L.DivIcon {
  const icon = L.divIcon(options)
  const createIcon = icon.createIcon.bind(icon)
  icon.createIcon = (oldIcon?: HTMLElement) => {
    const element = createIcon(oldIcon)
    element.setAttribute('aria-label', label)
    element.title = label
    return element
  }
  return icon
}

function markerLabel(feature: MapFeature): string {
  const categories = uniqueProductCategories(feature.properties.products)
  const categoryLabel = categories.length ? `, danh mục sản phẩm: ${categories.map(({ name }) => name).join(', ')}` : ''
  return `${feature.properties.name}, ${feature.properties.type_label}${categoryLabel}`
}

function markerIcon(feature: MapFeature, selected: boolean): L.DivIcon {
  const style = locationTypeStyle(feature.properties.type)
  const shop = featureKind(feature) === 'shop'
  // HTML chỉ ghép từ hằng số nội bộ; tên địa điểm được gắn qua textContent ở tooltip.
  // Cửa hàng/cơ sở là ghim vuông bo góc (lớp is-shop), điểm du lịch là ghim giọt nước: khác hình, không chỉ khác màu.
  return labelledDivIcon(
    {
      className: 'ocop-marker-anchor',
      html: `<span class="ocop-marker${shop ? ' is-shop' : ''}${selected ? ' is-selected' : ''}" style="--marker-color:${style.color};--marker-on:${style.onColor ?? 'var(--ocop-white)'}"><i class="bi bi-${style.markerIcon}" aria-hidden="true"></i></span>`,
      // Marker là hình vuông 34px xoay -45°, đỉnh nhọn nằm dưới tâm khoảng 24px.
      iconSize: [34, 34],
      // Ghim vuông của cửa hàng neo ở tâm.
      iconAnchor: shop ? [17, 17] : [17, 40],
      tooltipAnchor: shop ? [0, -22] : [0, -38],
    },
    markerLabel(feature),
  )
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;')
}

// Phải khớp --cluster-size trong CSS bên dưới: vòng có kích thước cố định để chữ không làm nó méo thành hình bầu dục.
const CLUSTER_SIZE = 96
// Mọi loại hình dùng chung một lớp cụm; bán kính gom bằng đường kính vòng nên hai vòng không thể đè lên nhau.
const CLUSTER_KEY = 'all'
const MIXED_CLUSTER_LABEL = 'Nhiều loại'

function categoryClusterIcon(cluster: L.MarkerCluster): L.DivIcon {
  const count = cluster.getChildCount()
  const childFeatures = cluster.getAllChildMarkers().flatMap((marker) => {
    const feature = featureByMarker.get(marker)
    return feature ? [feature] : []
  })
  const types = new Set(childFeatures.map((feature) => feature.properties.type))
  const singleType = types.size === 1 ? childFeatures[0].properties.type : null
  const label = singleType ? childFeatures[0].properties.type_label : MIXED_CLUSTER_LABEL
  const categories = countMapProductCategories(childFeatures)
  const visibleCategories = categories.slice(0, 3)
  const additionalCount = Math.max(0, categories.length - visibleCategories.length)
  // Cụm một loại hình lấy màu của loại đó; cụm nhiều loại dùng màu trung tính của hệ thiết kế.
  const style = singleType ? locationTypeStyle(singleType) : { color: 'var(--ocop-mist-900)', onColor: 'var(--ocop-white)' }
  const categoryMarkup = visibleCategories
    .map(
      (category) =>
        `<span class="ocop-category-cluster-item" title="${escapeHtml(category.name)}"><span>${escapeHtml(category.name)}</span><b>${category.location_count}</b></span>`,
    )
    .join('')
  const additionalMarkup = additionalCount
    ? `<span class="ocop-category-cluster-more">+${additionalCount} nhóm</span>`
    : ''
  const categoryLabel = categories.length
    ? `. Danh mục sản phẩm: ${categories.map(({ name, location_count }) => `${name} (${location_count} địa điểm)`).join(', ')}${additionalCount ? `, còn ${additionalCount} nhóm khác` : ''}`
    : ''
  return labelledDivIcon(
    {
      html: `<div class="ocop-category-cluster" aria-hidden="true" style="--cluster-color:${style.color};--cluster-on:${style.onColor ?? 'var(--ocop-white)'}"><span class="ocop-category-cluster-type">${escapeHtml(label)}</span><strong>${count}</strong>${categoryMarkup || additionalMarkup ? `<div class="ocop-category-cluster-categories">${categoryMarkup}${additionalMarkup}</div>` : ''}</div>`,
      className: 'ocop-category-cluster-anchor',
      iconSize: new L.Point(CLUSTER_SIZE, CLUSTER_SIZE),
      iconAnchor: new L.Point(CLUSTER_SIZE / 2, CLUSTER_SIZE / 2),
    },
    `Cụm ${count} địa điểm (${label})${categoryLabel}, bấm để phóng to`,
  )
}

/** Enter và Space là hai phím kích hoạt nút; Leaflet chỉ chuyển 'keypress', không tự đổi thành 'click'. */
function isActivationKey(event: KeyboardEvent | undefined): boolean {
  return Boolean(event) && (event!.key === 'Enter' || event!.key === ' ' || event!.keyCode === 13 || event!.keyCode === 32)
}

/** Trạng thái chọn đổi trực tiếp class của marker đang có (không tạo lại phần tử) để giữ focus bàn phím. */
function setMarkerSelected(slug: string, selected: boolean): void {
  const marker = markers.get(slug)
  const feature = featuresBySlug.get(slug)
  if (!marker || !feature) return
  // Lưu icon mới cho lần Leaflet tạo lại phần tử (cụm tách/gộp), còn phần tử đang hiển thị chỉ đổi class.
  marker.options.icon = markerIcon(feature, selected)
  marker.getElement()?.querySelector('.ocop-marker')?.classList.toggle('is-selected', selected)
}

function tooltipContent(feature: MapFeature): HTMLElement {
  const wrapper = document.createElement('span')
  const name = document.createElement('strong')
  name.textContent = feature.properties.name
  const meta = document.createElement('small')
  meta.textContent = `${feature.properties.type_label} · ${feature.properties.district}`
  wrapper.append(name, document.createElement('br'), meta)
  const categories = uniqueProductCategories(feature.properties.products)
  if (categories.length) {
    const categoryMeta = document.createElement('small')
    categoryMeta.textContent = `Danh mục sản phẩm: ${categories.map(({ name: categoryName }) => categoryName).join(', ')}`
    wrapper.append(document.createElement('br'), categoryMeta)
  }
  return wrapper
}

function useTileProvider(index: number): void {
  if (!map) return
  const provider = TILE_PROVIDERS[index]
  if (!provider) {
    loadError.value = 'Không tải được ảnh nền bản đồ. Các điểm du lịch vẫn hiển thị bình thường.'
    return
  }
  tileLayer?.remove()
  let hasLoadedTile = false
  let errorCount = 0
  tileLayer = L.tileLayer(provider.url, {
    attribution: provider.attribution,
    subdomains: provider.subdomains,
    maxZoom: 19,
  })
  tileLayer.on('tileload', () => {
    hasLoadedTile = true
  })
  tileLayer.on('tileerror', () => {
    errorCount += 1
    if (!hasLoadedTile && errorCount === TILE_ERRORS_BEFORE_FALLBACK) useTileProvider(index + 1)
  })
  tileLayer.addTo(map)
}

function renderMarkers(fitToFeatures: boolean): void {
  if (!map) return
  if (!props.cluster && !markerLayer) return
  if (markerLayer) markerLayer.clearLayers()
  for (const cluster of clusterLayers.values()) cluster.remove()
  clusterLayers.clear()
  markers.clear()
  featuresBySlug.clear()
  featureByMarker = new WeakMap<L.Marker, MapFeature>()
  const drawn: L.LatLngTuple[] = []

  // Điểm không có tọa độ hợp lệ (null, [0,0], ngoài khung Lâm Đồng) bị bỏ qua để không làm hỏng cả bản đồ.
  for (const feature of props.features) {
    if (!hasValidCoordinates(feature)) continue
    try {
      const [longitude, latitude] = feature.geometry.coordinates
      const slug = feature.properties.slug
      const marker = L.marker([latitude, longitude], {
        icon: markerIcon(feature, slug === props.selectedSlug),
        title: markerLabel(feature),
        keyboard: true,
        riseOnHover: true,
      })
      marker.bindTooltip(tooltipContent(feature), { direction: 'top' })
      marker.on('click', () => emit('select', slug))
      marker.on('keypress', (event: L.LeafletEvent) => {
        const keyboardEvent = (event as L.LeafletKeyboardEvent).originalEvent
        if (!isActivationKey(keyboardEvent)) return
        keyboardEvent.preventDefault()
        emit('select', slug)
      })
      featureByMarker.set(marker, feature)
      if (props.cluster) {
        let cluster = clusterLayers.get(CLUSTER_KEY)
        if (!cluster) {
          cluster = L.markerClusterGroup({
            showCoverageOnHover: false,
            maxClusterRadius: CLUSTER_SIZE,
            disableClusteringAtZoom: 16,
            iconCreateFunction: categoryClusterIcon,
          })
          cluster.on('clusterkeypress', (event: L.LeafletEvent) => {
            const keyboardEvent = (event as L.LeafletKeyboardEvent).originalEvent
            if (keyboardEvent?.key !== ' ' && keyboardEvent?.keyCode !== 32) return
            keyboardEvent.preventDefault()
            ;(event as unknown as { layer: L.MarkerCluster }).layer.zoomToBounds({ padding: [24, 24] })
          })
          cluster.addTo(map)
          clusterLayers.set(CLUSTER_KEY, cluster)
        }
        marker.addTo(cluster)
      } else {
        marker.addTo(markerLayer as L.LayerGroup)
      }
      markers.set(slug, marker)
      featuresBySlug.set(slug, feature)
      drawn.push([latitude, longitude])
    } catch {
      // Một marker lỗi không được làm mất các marker còn lại.
    }
  }

  if (fitToFeatures && drawn.length && !props.selectedSlug) {
    map.fitBounds(L.latLngBounds(drawn), { padding: [32, 32], maxZoom: 13 })
  }
  focusSelected()
}

function focusSelected(previousSlug: string | null = null): void {
  if (!map) return
  cancelPendingFocus()
  if (previousSlug && previousSlug !== props.selectedSlug) {
    setMarkerSelected(previousSlug, false)
    markers.get(previousSlug)?.closeTooltip()
  }
  const slug = props.selectedSlug
  if (!slug) return
  const marker = markers.get(slug)
  // Điểm không có tọa độ hợp lệ không có marker: thẻ thông tin vẫn hiện ở panel nhưng bản đồ không di chuyển.
  if (!marker) return
  setMarkerSelected(slug, true)

  // Điểm đang chọn đã có thẻ thông tin nên không mở thêm tooltip trùng tên (dễ bị thẻ che mất một nửa).
  marker.closeTooltip()
  const reveal = () => {
    if (!map || props.selectedSlug !== slug) return
    const cluster = clusterLayers.get(CLUSTER_KEY)
    if (cluster) {
      cluster.zoomToShowLayer(marker, () => {
        marker.closeTooltip()
        keepSelectedInView()
        emitSelectedPosition()
      })
    } else {
      emitSelectedPosition()
    }
  }

  const target = marker.getLatLng()
  const targetZoom = Math.max(map.getZoom(), 14)
  if (!canAnimateMap()) {
    if (!clusterLayers.has(CLUSTER_KEY)) {
      map.setView(target, Math.max(map.getZoom(), 13))
    }
    reveal()
    return
  }
  // Đã đứng đúng chỗ thì không bay lại (flyTo với quãng đường bằng 0 làm bản đồ giật).
  if (map.getCenter().distanceTo(target) < 12 && map.getZoom() >= targetZoom) {
    reveal()
    return
  }
  map.stop()
  pendingFocus = () => {
    pendingFocus = null
    reveal()
  }
  map.once('moveend', pendingFocus)
  map.flyTo(target, targetZoom, { duration: 0.85 })
}

/** Sau khi đổi kích thước khung, đảm bảo marker đang chọn vẫn nằm trong tầm nhìn. */
function keepSelectedInView(): void {
  if (!map || !props.selectedSlug) return
  const marker = markers.get(props.selectedSlug)
  if (marker) {
    map.panInside(marker.getLatLng(), {
      paddingTopLeft: [48, 56],
      paddingBottomRight: [48, 48],
      animate: false,
    })
  }
}

function selectedLatLng(): L.LatLng | null {
  return (props.selectedSlug ? markers.get(props.selectedSlug)?.getLatLng() : null) ?? null
}

function emitSelectedPosition(): void {
  if (!map || !props.selectedSlug) return
  const marker = markers.get(props.selectedSlug)
  if (!marker) return
  const point = map.latLngToContainerPoint(marker.getLatLng())
  const size = map.getSize()
  emit('selected-position', {
    slug: props.selectedSlug,
    x: point.x,
    y: point.y,
    width: size.x,
    height: size.y,
  })
}

function renderUserPosition(): void {
  if (!map || !userLayer) return
  userLayer.clearLayers()
  if (!props.userPosition) return
  const position: L.LatLngTuple = [props.userPosition.latitude, props.userPosition.longitude]
  // Màu viền và nền lấy từ token qua class .ocop-user-position (CSS ghi đè thuộc tính SVG).
  L.circleMarker(position, {
    radius: 9,
    weight: 3,
    fillOpacity: 1,
    className: 'ocop-user-position',
  })
    .bindTooltip('Vị trí của bạn', { direction: 'top' })
    .addTo(userLayer)
  if (props.route?.length) return // renderRoute tự căn khung theo tuyến đường.
  cancelPendingFocus()

  const destination = selectedLatLng()
  if (destination) {
    // Có điểm đang chọn: không kéo bản đồ về phía người dùng mà ôm cả hai điểm.
    markers.get(props.selectedSlug as string)?.closeTooltip()
    moveToBounds(L.latLngBounds([position, destination]), { padding: [56, 56], maxZoom: 15 })
  } else if (isInsideLamDong(props.userPosition)) {
    map.setView(position, Math.max(map.getZoom(), 11))
  }
}

function renderLinks(): void {
  if (!map) return
  linkLayer?.remove()
  linkLayer = null
  if (!props.links.length) return
  const group = L.layerGroup()
  for (const [fromSlug, toSlug] of props.links) {
    const from = markers.get(fromSlug)?.getLatLng()
    const to = markers.get(toSlug)?.getLatLng()
    if (from && to) L.polyline([from, to], { className: 'ocop-link-line', weight: 3, dashArray: '2 9', opacity: 0.9 }).addTo(group)
  }
  linkLayer = group.addTo(map)
}

function renderRoute(): void {
  if (!map) return
  routeLayer?.remove()
  routeLayer = null
  if (!props.route?.length) return
  const points = props.route.map(([longitude, latitude]) => [latitude, longitude] as L.LatLngTuple)
  routeLayer = L.polyline(points, { className: 'ocop-route-line', weight: 5, opacity: 0.85 }).addTo(map)
  if (props.selectedSlug) markers.get(props.selectedSlug)?.closeTooltip()
  cancelPendingFocus()
  moveToBounds(routeLayer.getBounds(), { padding: [40, 40] })
}

/** Đưa khung nhìn về toàn bộ các điểm đang hiển thị; chưa có điểm nào thì về vị trí ban đầu. */
function resetView(): void {
  if (!map) return
  cancelPendingFocus()
  const points = [...markers.values()].map((marker) => marker.getLatLng())
  if (points.length) moveToBounds(L.latLngBounds(points), { padding: [40, 40], maxZoom: 12 })
  else map.setView(LAM_DONG_CENTER, props.initialZoom)
}

defineExpose({ resetView })

async function initialize(): Promise<void> {
  if (!container.value) return
  try {
    map = L.map(container.value, { zoomControl: true, attributionControl: true })
    map.setView(LAM_DONG_CENTER, props.initialZoom)
    useTileProvider(0)

    if (props.cluster) {
      // Plugin gom cụm đọc biến toàn cục L theo chuẩn UMD.
      ;(window as unknown as { L: typeof L }).L = L
      await import('leaflet.markercluster')
      if (isUnmounted || !map) return
    } else {
      markerLayer = L.layerGroup()
      markerLayer.addTo(map)
    }
    userLayer = L.layerGroup().addTo(map)

    renderMarkers(true)
    renderUserPosition()
    renderRoute()
    renderLinks()
    map.on('moveend zoomend', emitSelectedPosition)

    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        map?.invalidateSize()
        keepSelectedInView()
      })
      resizeObserver.observe(container.value)
    }
  } catch {
    loadError.value = 'Không thể khởi tạo bản đồ. Vui lòng tải lại trang.'
  }
}

watch(
  () => props.features,
  () => {
    renderMarkers(true)
    renderLinks()
  },
)
watch(() => props.links, renderLinks)
watch(() => props.selectedSlug, (_slug, previousSlug) => focusSelected(previousSlug ?? null))
watch(() => props.userPosition, renderUserPosition)
watch(() => props.route, renderRoute)

onMounted(() => {
  void initialize()
})

onBeforeUnmount(() => {
  isUnmounted = true
  cancelPendingFocus()
  resizeObserver?.disconnect()
  map?.remove()
  map = null
  markerLayer = null
  clusterLayers.clear()
  userLayer = null
  routeLayer = null
  linkLayer = null
  tileLayer = null
  markers.clear()
  featuresBySlug.clear()
})
</script>

<template>
  <div class="leaflet-map-shell">
    <div ref="container" class="leaflet-map" role="region" :aria-label="label" />
    <p v-if="loadError" class="map-load-error" role="alert">{{ loadError }}</p>
  </div>
</template>

<style scoped>
.leaflet-map-shell {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: inherit;
}

.leaflet-map {
  width: 100%;
  height: 100%;
  min-height: inherit;
  border-radius: inherit;
  background: var(--ocop-surface-muted);
}

.map-load-error {
  position: absolute;
  z-index: 500;
  inset: auto 12px 12px;
  margin: 0;
  padding: 10px var(--ocop-space-3);
  border-radius: var(--ocop-radius-sm);
  background: var(--ocop-danger-soft);
  color: var(--ocop-danger);
  font-size: var(--ocop-font-size-small);
}
</style>

<style>
.ocop-user-position {
  stroke: var(--ocop-white);
  fill: var(--ocop-location-user);
}

.ocop-route-line {
  stroke: var(--ocop-location-route);
}

.ocop-link-line {
  stroke: var(--ocop-mist-950);
  stroke-linecap: round;
}

.leaflet-tooltip small {
  font-size: var(--ocop-font-size-caption);
}

/* Cụm theo loại hình: tên loại lấy từ dữ liệu, số lượng lấy từ marker con. */
.leaflet-container .ocop-category-cluster-anchor {
  border: 0;
  background: transparent;
}

.ocop-category-cluster {
  --cluster-size: 96px;
  --cluster-text-width: 76px;
  --cluster-count-size: 22px;
  box-sizing: border-box;
  display: grid;
  width: var(--cluster-size);
  height: var(--cluster-size);
  overflow: hidden;
  place-items: center;
  align-content: center;
  gap: 1px;
  border: 3px solid var(--ocop-white);
  border-radius: 50%;
  background: var(--cluster-color, var(--ocop-mist-900));
  box-shadow: 0 8px 18px color-mix(in srgb, var(--ocop-neutral-900) 30%, transparent);
  color: var(--cluster-on, var(--ocop-white));
  text-align: center;
}

.ocop-category-cluster-type {
  max-width: var(--cluster-text-width);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--ocop-font-size-caption);
  line-height: 1.15;
}

.ocop-category-cluster-categories {
  display: grid;
  max-width: var(--cluster-text-width);
  gap: 1px;
  font-size: var(--ocop-font-size-caption);
  line-height: 1.05;
}

.ocop-category-cluster-item {
  display: flex;
  min-width: 0;
  justify-content: center;
  gap: 3px;
}

.ocop-category-cluster-item span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ocop-category-cluster-more {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ocop-category-cluster strong {
  min-width: var(--cluster-count-size);
  border-radius: var(--ocop-radius-pill);
  background: var(--ocop-white);
  color: var(--ocop-mist-950);
  font-size: var(--ocop-font-size-small);
  line-height: var(--cluster-count-size);
}

/* Nút phóng to, thu nhỏ đủ vùng chạm. */
.leaflet-container .leaflet-control-zoom a {
  width: 44px;
  height: 44px;
  line-height: 44px;
}

.ocop-marker-anchor {
  border: 0;
  background: transparent;
}

.ocop-marker {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border: 2px solid var(--ocop-white);
  border-radius: 50% 50% 50% var(--ocop-radius-xs);
  background: var(--marker-color, var(--ocop-primary-700));
  box-shadow: 0 6px 14px color-mix(in srgb, var(--ocop-neutral-900) 28%, transparent);
  color: var(--marker-on, var(--ocop-white));
  font-size: var(--ocop-font-size-body);
  transform: rotate(-45deg);
  transition: transform 160ms ease;
}

.ocop-marker i {
  transform: rotate(45deg);
}

/* Cửa hàng, cơ sở sản xuất: ghim vuông bo góc, không xoay. */
.ocop-marker.is-shop {
  border-radius: var(--ocop-radius-md);
  transform: none;
}

.ocop-marker.is-shop i {
  transform: none;
}

.ocop-marker.is-shop.is-selected {
  transform: scale(1.18);
}

.ocop-marker.is-selected {
  outline: 3px solid color-mix(in srgb, var(--ocop-star) 70%, transparent);
  transform: rotate(-45deg) scale(1.18);
}

.leaflet-marker-icon:focus-visible .ocop-marker {
  outline: 3px solid color-mix(in srgb, var(--ocop-primary-500) 60%, transparent);
}
</style>
