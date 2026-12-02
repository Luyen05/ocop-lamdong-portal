// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import L from 'leaflet'
import { describe, expect, it, vi } from 'vitest'

import LeafletMap from '@/components/map/LeafletMap.vue'
import type { MapFeature } from '@/types/location'

const features: MapFeature[] = [
  {
    type: 'Feature',
    geometry: { type: 'Point', coordinates: [108.547398, 11.879583] },
    properties: {
      id: 1,
      slug: 'cau-dat-farm',
      name: '<img src=x onerror=alert(1)>',
      type: 'tea_coffee_farm',
      type_label: 'Đồi chè & cà phê',
      district: 'Đà Lạt',
      address: 'Xuân Trường',
      opening_hours: null,
      ticket_price: null,
      rating_avg: 0,
      primary_image_url: null,
    },
  },
]

describe('LeafletMap', () => {
  it('ve marker theo loai hinh, phat su kien chon va khong chen html tu du lieu', async () => {
    const wrapper = mount(LeafletMap, {
      attachTo: document.body,
      props: { features, cluster: false },
    })
    await flushPromises()

    const marker = wrapper.find('.leaflet-marker-icon')
    expect(marker.exists()).toBe(true)
    expect(marker.find('.bi-cup-hot-fill').exists()).toBe(true)
    expect(document.body.querySelector('img[src="x"]')).toBeNull()

    await marker.trigger('click')
    expect(wrapper.emitted('select')?.[0]).toEqual(['cau-dat-farm'])

    await wrapper.setProps({ route: [[108.4383, 11.9404], [108.547398, 11.879583]] })
    expect(wrapper.find('path.leaflet-interactive').exists()).toBe(true)
    wrapper.unmount()
  })

  it('cua hang ve ghim vuong (is-shop) va duong noi san xuat - ban nam tren ban do', async () => {
    const shop: MapFeature = {
      ...features[0],
      geometry: { type: 'Point', coordinates: [108.4494, 11.943] },
      properties: { ...features[0].properties, slug: 'cua-hang', name: 'Cửa hàng', type: 'ocop_store', type_label: 'Cửa hàng OCOP', kind: 'shop' },
    }
    const workshop: MapFeature = {
      ...shop,
      geometry: { type: 'Point', coordinates: [108.3474, 11.9908] },
      properties: { ...shop.properties, slug: 'co-so', name: 'Cơ sở', type: 'workshop', type_label: 'Cơ sở sản xuất' },
    }
    const wrapper = mount(LeafletMap, {
      attachTo: document.body,
      props: { features: [features[0], shop, workshop], cluster: false, links: [['co-so', 'cua-hang']] },
    })
    await flushPromises()

    expect(wrapper.findAll('.ocop-marker')).toHaveLength(3)
    expect(wrapper.findAll('.ocop-marker.is-shop')).toHaveLength(2)
    expect(wrapper.find('.ocop-marker.is-shop .bi-bag-fill').exists()).toBe(true)
    expect(wrapper.findAll('path.ocop-link-line')).toHaveLength(1)

    await wrapper.setProps({ links: [] })
    expect(wrapper.findAll('path.ocop-link-line')).toHaveLength(0)
    wrapper.unmount()
  })

  function pointAt(slug: string, name: string, coordinates: unknown): MapFeature {
    return {
      ...features[0],
      geometry: { type: 'Point', coordinates } as MapFeature['geometry'],
      properties: { ...features[0].properties, slug, name },
    }
  }

  const press = (element: Element, key: string) => {
    const event = new KeyboardEvent('keypress', { key, bubbles: true, cancelable: true })
    element.dispatchEvent(event)
    return event
  }

  it('Enter va Space tren marker chon diem, phim khac thi khong, marker co nhan doc duoc', async () => {
    const wrapper = mount(LeafletMap, { attachTo: document.body, props: { features, cluster: false } })
    await flushPromises()
    const marker = wrapper.get('.leaflet-marker-icon').element

    expect(marker.getAttribute('aria-label')).toBe('<img src=x onerror=alert(1)>, Đồi chè & cà phê')
    expect(marker.getAttribute('title')).toContain('Đồi chè & cà phê')
    expect(marker.getAttribute('role')).toBe('button')
    expect(marker.getAttribute('tabindex')).toBe('0')

    press(marker, 'a')
    expect(wrapper.emitted('select')).toBeUndefined()
    expect(press(marker, 'Enter').defaultPrevented).toBe(true)
    expect(press(marker, ' ').defaultPrevented).toBe(true)
    expect(wrapper.emitted('select')).toEqual([['cau-dat-farm'], ['cau-dat-farm']])
    wrapper.unmount()
  })

  it('hien thi danh muc duy nhat tren nhan va tooltip marker', async () => {
    const feature: MapFeature = {
      ...features[0],
      properties: {
        ...features[0].properties,
        products: [
          { id: 1, name: 'Dâu sấy', slug: 'dau-say', star: 3, primary_image_url: null, category_slug: 'dau-tay', category_name: 'Dâu tây' },
          { id: 2, name: 'Dâu tươi', slug: 'dau-tuoi', star: 3, primary_image_url: null, category_slug: 'dau-tay', category_name: 'Dâu tây' },
          { id: 3, name: 'Hoa', slug: 'hoa', star: 3, primary_image_url: null, category_slug: 'hoa', category_name: 'Hoa' },
          { id: 4, name: 'Không công khai', slug: 'khong-cong-khai', star: 3, primary_image_url: null, category_slug: null, category_name: null },
        ],
      },
    }
    const wrapper = mount(LeafletMap, { attachTo: document.body, props: { features: [feature], cluster: false } })
    await flushPromises()

    const marker = wrapper.get('.leaflet-marker-icon')
    expect(marker.attributes('aria-label')).toContain('danh mục sản phẩm: Dâu tây, Hoa')
    expect(marker.attributes('aria-label')).not.toContain('Không công khai')
    await marker.trigger('mouseover')
    expect(wrapper.get('.leaflet-tooltip').text()).toContain('Danh mục sản phẩm: Dâu tây, Hoa')
    wrapper.unmount()
  })

  it('cum co icon ghim, so diem va cham icon theo loai hinh ben trong', async () => {
    const group = [
      pointAt('a', 'Điểm A', [108.5474, 11.8795]),
      pointAt('b', 'Cửa hàng B', [108.5484, 11.8795]),
      pointAt('c', 'Điểm C', [108.5494, 11.8795]),
    ]
    group[0].properties.type = 'tea_coffee_farm'
    group[0].properties.type_label = 'Đồi chè & cà phê'
    group[1].properties.type = 'ocop_store'
    group[1].properties.type_label = 'Cửa hàng OCOP'
    group[2].properties.type = 'tea_coffee_farm'
    group[2].properties.type_label = 'Đồi chè & cà phê'
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(800)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600)
    ;(window as unknown as { L: typeof L }).L = L
    await import('leaflet.markercluster')
    const wrapper = mount(LeafletMap, { attachTo: document.body, props: { features: group } })
    try {
      await vi.waitFor(() => expect(wrapper.find('.marker-cluster').exists()).toBe(true))
      const cluster = wrapper.get('.marker-cluster')

      expect(cluster.find('i.bi-geo-alt-fill').exists()).toBe(true)
      expect(cluster.text()).toContain('3')
      // Loại nhiều điểm nhất đứng trước; mỗi loại một chấm kèm icon của loại đó.
      const chipIcons = cluster.findAll('.ocop-cluster-type i').map((icon) => icon.classes().find((name) => name !== 'bi'))
      expect(chipIcons).toEqual(['bi-cup-hot-fill', 'bi-bag-fill'])
      expect(cluster.attributes('aria-label')).toBe('Nhóm 3 điểm: 2 Đồi chè & cà phê, 1 Cửa hàng OCOP, bấm để phóng to')
      expect(cluster.find('.ocop-cluster-types').attributes('aria-hidden')).toBe('true')
    } finally {
      wrapper.unmount()
      vi.restoreAllMocks()
    }
  })

  it('bo qua diem toa do null, [0,0] hoac ngoai Lam Dong ma khong lam hong marker con lai', async () => {
    const mixed = [
      pointAt('ok', 'Điểm tốt', [108.45, 11.94]),
      pointAt('null', 'Null', null),
      pointAt('zero', 'Zero', [0, 0]),
      pointAt('far', 'Hà Nội', [105.85, 21.03]),
      pointAt('nan', 'NaN', [Number.NaN, Number.NaN]),
    ]
    const wrapper = mount(LeafletMap, { attachTo: document.body, props: { features: mixed, cluster: false } })
    await flushPromises()
    expect(wrapper.findAll('.leaflet-marker-icon')).toHaveLength(1)
    expect(wrapper.find('.map-load-error').exists()).toBe(false)

    // Chon diem khong co marker: khong loi, khong phat su kien
    await wrapper.setProps({ selectedSlug: 'zero' })
    await wrapper.setProps({ selectedSlug: 'ok' })
    expect(wrapper.find('.map-load-error').exists()).toBe(false)
    wrapper.unmount()
  })

  it('doi diem chon chi doi class, giu nguyen phan tu marker (khong mat focus ban phim)', async () => {
    const two = [pointAt('a', 'A', [108.45, 11.94]), pointAt('b', 'B', [108.5, 11.95])]
    const wrapper = mount(LeafletMap, { attachTo: document.body, props: { features: two, cluster: false } })
    await flushPromises()
    const before = wrapper.findAll('.leaflet-marker-icon').map((item) => item.element)

    await wrapper.setProps({ selectedSlug: 'a' })
    expect(wrapper.findAll('.ocop-marker.is-selected')).toHaveLength(1)
    await wrapper.setProps({ selectedSlug: 'b' })
    const after = wrapper.findAll('.leaflet-marker-icon').map((item) => item.element)
    expect(after).toEqual(before)
    const selected = wrapper.findAll('.ocop-marker.is-selected')
    expect(selected).toHaveLength(1)
    expect(selected[0].element.closest('.leaflet-marker-icon')).toBe(after.find((item) => item.getAttribute('aria-label')?.startsWith('B,')))
    wrapper.unmount()
  })
})
