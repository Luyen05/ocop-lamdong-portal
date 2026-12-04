BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis;
-- Tìm kiếm không dấu (migration 018).
CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA public;

-- Cập nhật updated_at khi sửa dòng; giữ nguyên nếu chỉ tăng lượt xem (views).
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  IF (to_jsonb(NEW) - 'views' - 'updated_at') = (to_jsonb(OLD) - 'views' - 'updated_at') THEN
    NEW.updated_at = OLD.updated_at;
  ELSE
    NEW.updated_at = CURRENT_TIMESTAMP;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TABLE roles (
  id BIGSERIAL PRIMARY KEY,
  name VARCHAR(50) NOT NULL UNIQUE,
  description VARCHAR(255)
);

CREATE TABLE users (
  id BIGSERIAL PRIMARY KEY,
  role_id BIGINT NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
  email VARCHAR(150) NOT NULL UNIQUE,
  hashed_password VARCHAR(255),
  full_name VARCHAR(150) NOT NULL,
  phone VARCHAR(20),
  avatar_url VARCHAR(500),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  -- Xác nhận email và tùy chọn nhận thư thông báo (migration 017).
  email_verified_at TIMESTAMPTZ,
  email_notifications BOOLEAN NOT NULL DEFAULT TRUE,
  -- Tăng khi đổi mật khẩu để token cấp trước đó hết hiệu lực (migration 019).
  token_version INTEGER NOT NULL DEFAULT 0
);

-- Mã một lần gửi qua email (xác nhận email, đặt lại mật khẩu); chỉ lưu SHA-256 của mã.
CREATE TABLE user_email_tokens (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  purpose VARCHAR(20) NOT NULL
    CONSTRAINT user_email_tokens_purpose_check CHECK (purpose IN ('verify_email', 'reset_password')),
  token_hash CHAR(64) NOT NULL CONSTRAINT uq_user_email_tokens_hash UNIQUE,
  expires_at TIMESTAMPTZ NOT NULL,
  used_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_user_email_tokens_user ON user_email_tokens (user_id, purpose);

CREATE TABLE user_social_accounts (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  provider VARCHAR(20) NOT NULL,
  provider_user_id VARCHAR(255) NOT NULL,
  email VARCHAR(150),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_login_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT user_social_accounts_provider_check CHECK (provider IN ('google', 'facebook')),
  CONSTRAINT uq_social_account_provider_user UNIQUE (provider, provider_user_id),
  CONSTRAINT uq_social_account_user_provider UNIQUE (user_id, provider)
);

CREATE TABLE subjects (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  name VARCHAR(255) NOT NULL,
  type VARCHAR(50) NOT NULL,
  tax_code VARCHAR(50) UNIQUE,
  representative VARCHAR(150) NOT NULL,
  phone VARCHAR(20) NOT NULL,
  email VARCHAR(150),
  address TEXT NOT NULL,
  district VARCHAR(100) NOT NULL,
  geom GEOMETRY(Point, 4326),
  status VARCHAR(20) NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'approved', 'rejected')),
  reviewed_by BIGINT REFERENCES users(id) ON DELETE RESTRICT,
  reviewed_at TIMESTAMPTZ,
  rejection_reason TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_subjects_review_state CHECK (
    (status = 'pending' AND reviewed_by IS NULL AND reviewed_at IS NULL AND rejection_reason IS NULL)
    OR (status = 'approved' AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL AND rejection_reason IS NULL)
    OR (
      status = 'rejected'
      AND reviewed_by IS NOT NULL
      AND reviewed_at IS NOT NULL
      AND rejection_reason IS NOT NULL
      AND BTRIM(rejection_reason) <> ''
    )
  )
);

CREATE TABLE categories (
  id BIGSERIAL PRIMARY KEY,
  name VARCHAR(150) NOT NULL UNIQUE,
  slug VARCHAR(150) NOT NULL UNIQUE,
  description TEXT,
  icon VARCHAR(100),
  -- Danh mục ẩn không còn trong bộ lọc công khai và ô chọn khi tạo sản phẩm mới;
  -- sản phẩm đã thuộc danh mục vẫn hiển thị bình thường.
  is_visible BOOLEAN NOT NULL DEFAULT TRUE,
  sort_order INTEGER NOT NULL DEFAULT 0 CONSTRAINT categories_sort_order_check CHECK (sort_order >= 0)
);

CREATE TABLE data_sources (
  id BIGSERIAL PRIMARY KEY,
  title VARCHAR(500) NOT NULL,
  document_number VARCHAR(100),
  issuing_body VARCHAR(255),
  source_type VARCHAR(50) NOT NULL,
  published_at DATE,
  source_url TEXT NOT NULL UNIQUE,
  local_path VARCHAR(500),
  sha256 VARCHAR(64),
  retrieved_at DATE NOT NULL,
  CONSTRAINT data_source_sha256_format CHECK (
    sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'
  )
);

CREATE TABLE ocop_products (
  id BIGSERIAL PRIMARY KEY,
  subject_id BIGINT NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
  category_id BIGINT NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
  name VARCHAR(255) NOT NULL,
  slug VARCHAR(255) NOT NULL UNIQUE,
  star SMALLINT CHECK (star BETWEEN 3 AND 5),
  price NUMERIC(12,2) DEFAULT 0 CHECK (price >= 0),
  unit VARCHAR(50),
  cert_code VARCHAR(100) UNIQUE,
  cert_year SMALLINT CHECK (cert_year BETWEEN 2000 AND 2100),
  cert_issued_at DATE,
  cert_expires_at DATE,
  issuing_authority VARCHAR(255),
  certificate_url VARCHAR(500),
  certificate_storage_path VARCHAR(500),
  vietgap_code VARCHAR(100),
  description TEXT,
  story TEXT,
  ingredients TEXT,
  usage_instructions TEXT,
  rating_avg NUMERIC(3,2) NOT NULL DEFAULT 0 CHECK (rating_avg BETWEEN 0 AND 5),
  views INTEGER NOT NULL DEFAULT 0 CHECK (views >= 0),
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  status VARCHAR(20) NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'pending', 'needs_revision', 'approved', 'rejected', 'suspended', 'archived')),
  submitted_at TIMESTAMPTZ,
  reviewed_by BIGINT REFERENCES users(id) ON DELETE RESTRICT,
  reviewed_at TIMESTAMPTZ,
  review_note TEXT,
  version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT product_certificate_dates CHECK (
    cert_issued_at IS NULL OR cert_expires_at IS NULL OR cert_expires_at > cert_issued_at
  )
);

CREATE TABLE product_sources (
  product_id BIGINT NOT NULL REFERENCES ocop_products(id) ON DELETE CASCADE,
  source_id BIGINT NOT NULL REFERENCES data_sources(id) ON DELETE RESTRICT,
  verification_level VARCHAR(2) NOT NULL
    CHECK (verification_level IN ('A', 'B1', 'B2', 'C')),
  original_address TEXT,
  evidence_role VARCHAR(30) NOT NULL
    CHECK (evidence_role IN ('recognition', 'identity', 'address', 'enrichment')),
  verified_at DATE NOT NULL,
  notes TEXT,
  PRIMARY KEY (product_id, source_id, evidence_role)
);

CREATE TABLE product_images (
  id BIGSERIAL PRIMARY KEY,
  product_id BIGINT NOT NULL REFERENCES ocop_products(id) ON DELETE CASCADE,
  storage_path VARCHAR(500) NOT NULL UNIQUE,
  image_url VARCHAR(1000) NOT NULL,
  alt_text VARCHAR(255),
  is_primary BOOLEAN NOT NULL DEFAULT FALSE,
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
  source_url VARCHAR(500),
  credit VARCHAR(255),
  license VARCHAR(100),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT product_images_source_url_check CHECK (
    source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'
  )
);

CREATE TABLE product_change_requests (
  id BIGSERIAL PRIMARY KEY,
  product_id BIGINT NOT NULL REFERENCES ocop_products(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
  request_type VARCHAR(20) NOT NULL CHECK (request_type IN ('update', 'delete')),
  proposed_data JSONB,
  reason TEXT,
  status VARCHAR(20) NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'needs_revision', 'approved', 'rejected', 'cancelled')),
  base_version INTEGER NOT NULL CHECK (base_version >= 1),
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_by BIGINT REFERENCES users(id) ON DELETE RESTRICT,
  reviewed_at TIMESTAMPTZ,
  review_note TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT product_change_payload CHECK (
    (request_type = 'update' AND proposed_data IS NOT NULL)
    OR (request_type = 'delete' AND proposed_data IS NULL)
  )
);

CREATE TABLE tourism_locations (
  id BIGSERIAL PRIMARY KEY,
  subject_id BIGINT REFERENCES subjects(id) ON DELETE SET NULL,
  name VARCHAR(255) NOT NULL,
  slug VARCHAR(255) NOT NULL UNIQUE,
  type VARCHAR(100) NOT NULL,
  -- Vị trí, xã/phường, địa chỉ chỉ được trống khi đang soạn (draft) hoặc đang bổ sung (needs_revision),
  -- xem tourism_locations_required_fields_check.
  district VARCHAR(100),
  address TEXT,
  geom GEOMETRY(Point, 4326),
  contact_phone VARCHAR(20),
  opening_hours VARCHAR(100),
  ticket_price NUMERIC(12,2) CHECK (ticket_price >= 0),
  services TEXT[] NOT NULL DEFAULT '{}',
  description TEXT,
  website VARCHAR(500),
  source_url TEXT,
  rating_avg NUMERIC(3,2) NOT NULL DEFAULT 0 CHECK (rating_avg BETWEEN 0 AND 5),
  views INTEGER NOT NULL DEFAULT 0 CHECK (views >= 0),
  status VARCHAR(20) NOT NULL DEFAULT 'draft'
    CONSTRAINT tourism_locations_status_check
    CHECK (status IN ('draft', 'pending', 'needs_revision', 'approved', 'rejected', 'archived')),
  -- Cách lấy vị trí: admin_import (nhóm nhập từ nguồn công khai), map_pin, device_gps,
  -- coordinates, google_maps_link (chủ thể khai báo). Độ chính xác chỉ có khi dùng GPS.
  location_source VARCHAR(20) NOT NULL DEFAULT 'admin_import'
    CONSTRAINT tourism_locations_location_source_check
    CHECK (location_source IN ('admin_import', 'map_pin', 'device_gps', 'coordinates', 'google_maps_link')),
  location_accuracy_m NUMERIC(8,2)
    CONSTRAINT tourism_locations_location_accuracy_check
    CHECK (location_accuracy_m IS NULL OR location_accuracy_m >= 0),
  submitted_at TIMESTAMPTZ,
  reviewed_by BIGINT REFERENCES users(id) ON DELETE RESTRICT,
  reviewed_at TIMESTAMPTZ,
  review_note TEXT,
  version INTEGER NOT NULL DEFAULT 1
    CONSTRAINT tourism_locations_version_check CHECK (version >= 1),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT tourism_locations_required_fields_check CHECK (
    status IN ('draft', 'needs_revision')
    OR (geom IS NOT NULL AND district IS NOT NULL AND address IS NOT NULL)
  )
);

CREATE TABLE location_images (
  id BIGSERIAL PRIMARY KEY,
  location_id BIGINT NOT NULL REFERENCES tourism_locations(id) ON DELETE CASCADE,
  image_url VARCHAR(500) NOT NULL,
  is_primary BOOLEAN NOT NULL DEFAULT FALSE,
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
  storage_path VARCHAR(500),
  alt_text VARCHAR(255),
  source_url VARCHAR(500),
  credit VARCHAR(255),
  license VARCHAR(100),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT location_images_source_url_check CHECK (
    source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'
  )
);

CREATE TABLE tourism_location_change_requests (
  id BIGSERIAL PRIMARY KEY,
  location_id BIGINT NOT NULL REFERENCES tourism_locations(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
  request_type VARCHAR(20) NOT NULL CHECK (request_type IN ('update', 'delete')),
  proposed_data JSONB,
  reason TEXT,
  status VARCHAR(20) NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'needs_revision', 'approved', 'rejected', 'cancelled')),
  base_version INTEGER NOT NULL CHECK (base_version >= 1),
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_by BIGINT REFERENCES users(id) ON DELETE RESTRICT,
  reviewed_at TIMESTAMPTZ,
  review_note TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT location_change_payload CHECK (
    (request_type = 'update' AND proposed_data IS NOT NULL)
    OR (request_type = 'delete' AND proposed_data IS NULL)
  )
);

CREATE TABLE location_ocop_products (
  location_id BIGINT NOT NULL REFERENCES tourism_locations(id) ON DELETE CASCADE,
  product_id BIGINT NOT NULL REFERENCES ocop_products(id) ON DELETE CASCADE,
  -- Vai trò của sản phẩm tại điểm: sản xuất tại đây, bán tại đây, hoặc chỉ trưng bày/giới thiệu.
  role VARCHAR(20) NOT NULL DEFAULT 'sold_here',
  PRIMARY KEY (location_id, product_id),
  CONSTRAINT location_ocop_products_role_check
    CHECK (role IN ('produced_here', 'sold_here', 'displayed'))
);

-- Tuyến tham quan: chuỗi điểm theo thứ tự (migration 016). Chỉ tuyến published hiện công khai.
CREATE TABLE tourism_routes (
  id BIGSERIAL PRIMARY KEY,
  slug VARCHAR(255) NOT NULL UNIQUE,
  name VARCHAR(255) NOT NULL,
  description TEXT,
  duration_text VARCHAR(100),
  status VARCHAR(20) NOT NULL DEFAULT 'draft'
    CONSTRAINT tourism_routes_status_check CHECK (status IN ('draft', 'published', 'archived')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tourism_route_stops (
  route_id BIGINT NOT NULL REFERENCES tourism_routes(id) ON DELETE CASCADE,
  location_id BIGINT NOT NULL REFERENCES tourism_locations(id) ON DELETE CASCADE,
  position SMALLINT NOT NULL CONSTRAINT tourism_route_stops_position_check CHECK (position >= 1),
  note TEXT,
  PRIMARY KEY (route_id, location_id),
  CONSTRAINT uq_tourism_route_stops_position UNIQUE (route_id, position)
);
CREATE INDEX idx_tourism_route_stops_location ON tourism_route_stops (location_id);

CREATE TABLE reviews (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  product_id BIGINT REFERENCES ocop_products(id) ON DELETE CASCADE,
  location_id BIGINT REFERENCES tourism_locations(id) ON DELETE CASCADE,
  rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'approved', 'rejected')),
  -- Admin kiểm duyệt gần nhất; tài khoản admin bị xóa thì giữ lại đánh giá.
  reviewed_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
  reviewed_at TIMESTAMPTZ,
  rejection_reason TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT review_exactly_one_target CHECK (
    (product_id IS NOT NULL AND location_id IS NULL) OR
    (product_id IS NULL AND location_id IS NOT NULL)
  ),
  CONSTRAINT reviews_rejection_reason_check CHECK (
    status <> 'rejected'
    OR (rejection_reason IS NOT NULL AND length(trim(rejection_reason)) > 0)
  )
);

CREATE TABLE news (
  id BIGSERIAL PRIMARY KEY,
  author_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  title VARCHAR(255) NOT NULL,
  slug VARCHAR(255) NOT NULL UNIQUE,
  category VARCHAR(100) NOT NULL,
  summary TEXT NOT NULL,
  content TEXT NOT NULL,
  views INTEGER NOT NULL DEFAULT 0 CHECK (views >= 0),
  status VARCHAR(20) NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'published', 'archived')),
  published_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT published_news_has_date CHECK (status <> 'published' OR published_at IS NOT NULL)
);

CREATE TABLE news_images (
  id BIGSERIAL PRIMARY KEY,
  news_id BIGINT NOT NULL REFERENCES news(id) ON DELETE CASCADE,
  image_url VARCHAR(500) NOT NULL,
  is_primary BOOLEAN NOT NULL DEFAULT FALSE,
  sort_order INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0)
);

CREATE INDEX idx_subjects_geom ON subjects USING GIST (geom);
-- Truy vấn khoảng cách ép sang geography (mét) nên cần chỉ mục đúng kiểu biểu thức (migration 018).
CREATE INDEX idx_tourism_locations_geography ON tourism_locations USING GIST ((geom::geography));
CREATE INDEX idx_ocop_products_subject ON ocop_products (subject_id);
CREATE INDEX idx_ocop_products_category ON ocop_products (category_id);
CREATE INDEX idx_product_images_product ON product_images (product_id, sort_order);
CREATE INDEX idx_location_images_location ON location_images (location_id, sort_order);
CREATE INDEX idx_tourism_locations_geom ON tourism_locations USING GIST (geom);
CREATE INDEX idx_products_public_filters ON ocop_products (status, category_id, star);
CREATE INDEX idx_products_public_visibility ON ocop_products (status, is_demo, category_id, star);
CREATE UNIQUE INDEX uq_products_certificate_storage_path
  ON ocop_products (certificate_storage_path)
  WHERE certificate_storage_path IS NOT NULL;
CREATE INDEX idx_locations_public_filters ON tourism_locations (status, district, type);
CREATE INDEX idx_tourism_locations_subject ON tourism_locations (subject_id);
CREATE INDEX idx_location_ocop_products_product ON location_ocop_products (product_id);
CREATE INDEX idx_tourism_locations_review_queue ON tourism_locations (status, submitted_at);
CREATE UNIQUE INDEX uq_location_images_storage_path ON location_images (storage_path)
  WHERE storage_path IS NOT NULL;
CREATE UNIQUE INDEX uq_location_active_change_request
  ON tourism_location_change_requests (location_id)
  WHERE status IN ('pending', 'needs_revision');
CREATE INDEX idx_location_change_requests_subject
  ON tourism_location_change_requests (subject_id, status);
CREATE INDEX idx_reviews_product_status ON reviews (product_id, status);
CREATE INDEX idx_reviews_location_status ON reviews (location_id, status);
CREATE INDEX idx_product_sources_source ON product_sources (source_id);
CREATE UNIQUE INDEX uq_product_primary_image ON product_images (product_id) WHERE is_primary;
CREATE UNIQUE INDEX uq_product_active_change_request
  ON product_change_requests (product_id)
  WHERE status IN ('pending', 'needs_revision');
CREATE UNIQUE INDEX uq_location_primary_image ON location_images (location_id) WHERE is_primary;
CREATE UNIQUE INDEX uq_news_primary_image ON news_images (news_id) WHERE is_primary;
CREATE UNIQUE INDEX uq_review_user_product ON reviews (user_id, product_id) WHERE product_id IS NOT NULL;
CREATE UNIQUE INDEX uq_review_user_location ON reviews (user_id, location_id) WHERE location_id IS NOT NULL;

CREATE TRIGGER trg_users_updated_at BEFORE UPDATE ON users
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_subjects_updated_at BEFORE UPDATE ON subjects
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_products_updated_at BEFORE UPDATE ON ocop_products
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_product_change_requests_updated_at BEFORE UPDATE ON product_change_requests
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_locations_updated_at BEFORE UPDATE ON tourism_locations
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_location_change_requests_updated_at BEFORE UPDATE ON tourism_location_change_requests
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_reviews_updated_at BEFORE UPDATE ON reviews
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_news_updated_at BEFORE UPDATE ON news
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

INSERT INTO roles (name, description) VALUES
  ('admin', 'Quản trị hệ thống'),
  ('subject', 'Chủ thể OCOP hoặc nhà vườn'),
  ('user', 'Du khách/người dùng')
ON CONFLICT (name) DO NOTHING;

COMMIT;
