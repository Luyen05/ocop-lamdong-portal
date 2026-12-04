// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getAdminDashboard, getAdminStatistics, type AdminStatistics } from '@/services/admin'
import AdminDashboardView from '@/views/admin/AdminDashboardView.vue'

vi.mock('@/services/admin', () => ({ getAdminDashboard: vi.fn(), getAdminStatistics: vi.fn() }))

// Biểu đồ được kiểm thử riêng trong StatChart.spec; ở đây chỉ cần tiêu đề và số liệu truyền vào.
const StatChartStub = {
  props: ['title', 'description', 'items', 'summary'],
  template: '<article class="stat-chart-stub"><h3>{{ title }}</h3><p>{{ description }}</p><span class="summary">{{ summary }}</span><slot name="lead" /><slot /></article>',
}

const statistics: AdminStatistics = {
  generated_at: '2026-09-26T10:00:00+07:00',
  products_by_status: [
    { key: 'draft', count: 1 },
    { key: 'approved', count: 73 },
    { key: 'pending', count: 1 },
    { key: 'needs_revision', count: 1 },
    { key: 'rejected', count: 1 },
  ],
  approved_by_star: [
    { star: 3, count: 46 },
    { star: 4, count: 26 },
    { star: 5, count: 1 },
  ],
  approved_by_category: [
    { id: 1, name: 'Thực phẩm', slug: 'thuc-pham', count: 42 },
    { id: 2, name: 'Đồ uống', slug: 'do-uong', count: 20 },
    { id: 5, name: 'Sinh vật cảnh', slug: 'sinh-vat-canh', count: 0 },
  ],
  approved_by_district: [
    { district: 'xã Đức Trọng', count: 13 },
    { district: 'Đà Lạt', count: 10 },
  ],
  approved_by_month: [
    { month: '2026-08', count: 9 },
    { month: '2026-09', count: 11 },
  ],
  approved_without_review_date: 4,
  certificates: { expired: 1, expiring_soon: 0, expiring_window_days: 90, by_year: [{ year: 2025, count: 50 }] },
  top_viewed_products: [],
  subjects_by_status: [
    { key: 'approved', count: 35 },
    { key: 'pending', count: 1 },
  ],
  locations_by_type: [
    { key: 'tea_coffee_farm', count: 3 },
    { key: 'dairy_farm', count: 1 },
    { key: 'workshop', count: 7 },
    { key: 'ocop_store', count: 2 },
  ],
}

function mountView() {
  return mount(AdminDashboardView, {
    global: { stubs: { RouterLink: { props: ['to'], template: '<a :to="to"><slot /></a>' }, StatChart: StatChartStub } },
  })
}

describe('AdminDashboardView', () => {
  beforeEach(() => {
    vi.mocked(getAdminDashboard).mockResolvedValue({
      total_products: 60,
      approved_products: 45,
      pending_products: 5,
      pending_subject_applications: 3,
      pending_change_requests: 2,
      products_missing_decision: 8,
      pending_locations: 1,
      pending_location_change_requests: 0,
    })
    vi.mocked(getAdminStatistics).mockResolvedValue(statistics)
  })

  it('hien thi hang doi viec va so lieu chinh', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('60')
    // Hàng đợi việc cần làm: 5 sản phẩm + 2 yêu cầu sửa + 1 điểm du lịch + 3 hồ sơ chủ thể.
    expect(wrapper.text()).toContain('Có 11 việc đang chờ bạn xử lý')
    expect(wrapper.text()).toContain('Điểm du lịch chờ duyệt')
    expect(wrapper.text()).toContain('Sản phẩm mới chờ duyệt')
    expect(wrapper.text()).toContain('45 đang công khai (75%)')
    expect(wrapper.text()).toContain('Thiếu số quyết định8')
    // Số chủ thể và điểm du lịch lấy từ API thống kê.
    expect(wrapper.text()).toContain('Chủ thể đã duyệt35')
    // Thẻ điểm du lịch không đếm cửa hàng và cơ sở sản xuất.
    expect(wrapper.text()).toContain('Điểm du lịch42 loại hình · thêm 9 cơ sở, cửa hàng')
  })

  it('dem danh gia cho duyet vao hang doi viec', async () => {
    vi.mocked(getAdminDashboard).mockResolvedValueOnce({
      total_products: 60,
      approved_products: 45,
      pending_products: 5,
      pending_subject_applications: 3,
      pending_change_requests: 2,
      products_missing_decision: 8,
      pending_locations: 1,
      pending_location_change_requests: 0,
      pending_reviews: 4,
    })
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.text()).toContain('Có 15 việc đang chờ bạn xử lý')
    expect(wrapper.text()).toContain('Đánh giá chờ duyệt')
  })

  it('hien thi cac bieu do thong ke voi nhan tieng Viet', async () => {
    const wrapper = mountView()
    await flushPromises()

    const titles = wrapper.findAll('.stat-chart-stub h3').map((node) => node.text())
    expect(titles).toEqual([
      'Trạng thái hồ sơ sản phẩm',
      'Hạng sao OCOP',
      'Theo nhóm sản phẩm',
      '2 xã, phường có nhiều sản phẩm nhất',
      'Sản phẩm được duyệt theo tháng',
      'Giấy chứng nhận OCOP',
      'Địa điểm trên bản đồ theo loại hình',
    ])
    const text = wrapper.text()
    // Trạng thái sắp theo thứ tự cố định, đã duyệt đứng đầu, kèm tỉ lệ.
    expect(text).toContain('94,8%')
    expect(text).toContain('Đã duyệt: 73 hồ sơ; Chờ duyệt: 1 hồ sơ; Cần bổ sung: 1 hồ sơ')
    expect(text).toContain('1 nhóm chưa có sản phẩm được duyệt.')
    expect(text).toContain('Xã Đức Trọng: 13 sản phẩm')
    expect(text).toContain('Tháng 8/2026: 9 sản phẩm; Tháng 9/2026: 11 sản phẩm')
    expect(text).toContain('4 sản phẩm nhập sẵn không có ngày duyệt')
    expect(text).toContain('Đồi chè, cà phê: 3 điểm')
    expect(text).toContain('Cơ sở sản xuất: 7 điểm; Cửa hàng OCOP: 2 điểm')
    expect(text).toContain('4 điểm du lịch và 9 cơ sở, cửa hàng đang hiển thị')
    // Chưa có lượt xem: trạng thái rỗng có giải thích, không vẽ biểu đồ toàn số 0.
    expect(text).toContain('Chưa ghi nhận lượt xem nào')
  })

  it('bao loi rieng cho phan thong ke va cho thu lai', async () => {
    vi.mocked(getAdminStatistics).mockRejectedValueOnce(new Error('network'))
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('Chưa tải được số liệu thống kê.')
    // Hàng đợi việc vẫn hiển thị bình thường.
    expect(wrapper.text()).toContain('Có 11 việc đang chờ bạn xử lý')

    await wrapper.get('[role="alert"] button').trigger('click')
    await flushPromises()
    expect(getAdminStatistics).toHaveBeenCalledTimes(2)
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('lien ket so lieu mo dung bo loc cua danh sach san pham (A8)', async () => {
    const wrapper = mountView()
    await flushPromises()

    const targets = wrapper.findAll('a').map((link) => link.attributes('to'))
    expect(targets).toContain('/quan-tri/san-pham?status=pending')
    expect(targets).toContain('/quan-tri/san-pham?tab=changes')
    expect(targets).toContain('/quan-tri/san-pham?status=all&issue=missing_decision')
    expect(targets).toContain('/quan-tri/san-pham?status=approved&expiry=expired')
    const missing = wrapper.findAll('a').find((link) => link.text().includes('Bổ sung ngay'))
    expect(missing?.attributes('to')).toBe('/quan-tri/san-pham?status=all&issue=missing_decision')
  })

  it('loi tai viec can xu ly: khong bao da duyet het, hien dau gach va thong bao (B13)', async () => {
    vi.mocked(getAdminDashboard).mockRejectedValue(new Error('network'))
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.get('.dash-summary').text()).toBe('Chưa tải được việc cần xử lý.')
    expect(wrapper.text()).not.toContain('Mọi hồ sơ đã được duyệt')
    expect(wrapper.text()).not.toContain('Không còn việc nào')
    expect(wrapper.findAll('.task-num').every((node) => node.text() === '–')).toBe(true)
    expect(wrapper.findAll('.kpi-value')[0].text()).toBe('–')
    expect(wrapper.get('.task-count-badge').text()).toBe('Chưa có số liệu')
    expect(wrapper.get('.ad-alert[role="alert"]').text()).toContain('Thử lại')
  })

  it('ghi ro so da duyet va so dang cong khai (B17)', async () => {
    vi.mocked(getAdminDashboard).mockResolvedValue({
      total_products: 79,
      approved_products: 75,
      public_products: 63,
      pending_products: 1,
      pending_subject_applications: 0,
      pending_change_requests: 0,
      products_missing_decision: 0,
      pending_locations: 0,
      pending_location_change_requests: 0,
    })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('63 đang công khai')
    expect(wrapper.text()).toContain('75 đã duyệt')
    expect(wrapper.text()).toContain('chưa đủ điều kiện hiển thị')
  })
})
