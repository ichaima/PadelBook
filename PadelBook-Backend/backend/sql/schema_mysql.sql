-- Généré par `flask export-sql` (mysql)

CREATE TABLE clubs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	location VARCHAR(80) NOT NULL, 
	address VARCHAR(200), 
	description VARCHAR(500), 
	opens_at VARCHAR(5) NOT NULL, 
	closes_at VARCHAR(5) NOT NULL, 
	price_per_hour NUMERIC(8, 2) NOT NULL, 
	amenities VARCHAR(300), 
	status VARCHAR(10) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_clubs_status CHECK (status IN ('active', 'inactive')), 
	UNIQUE (name)
);

CREATE INDEX ix_clubs_location_status ON clubs (location, status);

CREATE TABLE roles (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE courts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	club_id INTEGER NOT NULL, 
	name VARCHAR(60) NOT NULL, 
	surface VARCHAR(10) NOT NULL, 
	status VARCHAR(15) NOT NULL, 
	price_per_hour NUMERIC(8, 2), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_courts_club_name UNIQUE (club_id, name), 
	CONSTRAINT ck_courts_surface CHECK (surface IN ('indoor', 'outdoor')), 
	CONSTRAINT ck_courts_status CHECK (status IN ('active', 'maintenance')), 
	FOREIGN KEY(club_id) REFERENCES clubs (id)
);

CREATE INDEX ix_courts_club_id ON courts (club_id);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	role_id INTEGER NOT NULL, 
	first_name VARCHAR(80) NOT NULL, 
	last_name VARCHAR(80) NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	phone VARCHAR(30), 
	city VARCHAR(80), 
	bio VARCHAR(500), 
	skill_level VARCHAR(20) NOT NULL, 
	skill_rating NUMERIC(3, 1) NOT NULL, 
	rating_count INTEGER NOT NULL, 
	rating_sum INTEGER NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	status VARCHAR(25) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_status CHECK (status IN ('active', 'suspended', 'pending_verification')), 
	CONSTRAINT ck_users_skill_level CHECK (skill_level IN ('beginner', 'intermediate', 'advanced')), 
	FOREIGN KEY(role_id) REFERENCES roles (id), 
	UNIQUE (email)
);

CREATE INDEX ix_users_role_id ON users (role_id);

CREATE INDEX ix_users_status ON users (status);

CREATE TABLE club_reviews (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	club_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	score INTEGER NOT NULL, 
	comment VARCHAR(300), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_club_reviews_once UNIQUE (club_id, user_id), 
	CONSTRAINT ck_club_reviews_score CHECK (score >= 1 AND score <= 5), 
	FOREIGN KEY(club_id) REFERENCES clubs (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_club_reviews_club_id ON club_reviews (club_id);

CREATE INDEX ix_club_reviews_user_id ON club_reviews (user_id);

CREATE TABLE reservations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	court_id INTEGER NOT NULL, 
	start_at DATETIME NOT NULL, 
	end_at DATETIME NOT NULL, 
	total_price NUMERIC(10, 2) NOT NULL, 
	status VARCHAR(15) NOT NULL, 
	created_at DATETIME NOT NULL, 
	cancelled_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_reservations_status CHECK (status IN ('confirmed', 'cancelled')), 
	CONSTRAINT ck_reservations_period CHECK (end_at > start_at), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(court_id) REFERENCES courts (id)
);

CREATE INDEX ix_reservations_court_start ON reservations (court_id, start_at);

CREATE INDEX ix_reservations_status_start ON reservations (status, start_at);

CREATE INDEX ix_reservations_user_id ON reservations (user_id);

CREATE TABLE token_blocklist (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	jti VARCHAR(64) NOT NULL, 
	token_type VARCHAR(16) NOT NULL, 
	user_id INTEGER, 
	revoked_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE UNIQUE INDEX ix_token_blocklist_jti ON token_blocklist (jti);

CREATE INDEX ix_token_blocklist_user_id ON token_blocklist (user_id);

CREATE TABLE matches (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	organizer_id INTEGER NOT NULL, 
	reservation_id INTEGER NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	description VARCHAR(300), 
	skill_level VARCHAR(20) NOT NULL, 
	max_players INTEGER NOT NULL, 
	status VARCHAR(15) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_matches_status CHECK (status IN ('open', 'full', 'cancelled')), 
	CONSTRAINT ck_matches_skill_level CHECK (skill_level IN ('all', 'beginner', 'intermediate', 'advanced')), 
	FOREIGN KEY(organizer_id) REFERENCES users (id), 
	UNIQUE (reservation_id), 
	FOREIGN KEY(reservation_id) REFERENCES reservations (id)
);

CREATE INDEX ix_matches_organizer_id ON matches (organizer_id);

CREATE TABLE payments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	reservation_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	amount NUMERIC(10, 2) NOT NULL, 
	discount_amount NUMERIC(10, 2) NOT NULL, 
	promo_code VARCHAR(30), 
	method VARCHAR(10) NOT NULL, 
	status VARCHAR(15) NOT NULL, 
	card_brand VARCHAR(20), 
	card_last4 VARCHAR(4), 
	provider_reference VARCHAR(120), 
	created_at DATETIME NOT NULL, 
	paid_at DATETIME, 
	refunded_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_payments_method CHECK (method IN ('online')), 
	CONSTRAINT ck_payments_status CHECK (status IN ('pending', 'paid', 'cancelled', 'refunded')), 
	UNIQUE (reservation_id), 
	FOREIGN KEY(reservation_id) REFERENCES reservations (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_payments_status_created ON payments (status, created_at);

CREATE INDEX ix_payments_user_id ON payments (user_id);

CREATE TABLE match_comments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	match_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	content VARCHAR(300) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_match_comments_match_id ON match_comments (match_id);

CREATE INDEX ix_match_comments_user_id ON match_comments (user_id);

CREATE TABLE match_participants (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	match_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	status VARCHAR(15) NOT NULL, 
	message VARCHAR(200), 
	joined_at DATETIME NOT NULL, 
	responded_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_match_participants UNIQUE (match_id, user_id), 
	CONSTRAINT ck_match_participants_status CHECK (status IN ('pending', 'accepted', 'rejected')), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_match_participants_match_id ON match_participants (match_id);

CREATE INDEX ix_match_participants_user_id ON match_participants (user_id);

CREATE TABLE match_ratings (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	match_id INTEGER NOT NULL, 
	rater_id INTEGER NOT NULL, 
	ratee_id INTEGER NOT NULL, 
	score INTEGER NOT NULL, 
	impression VARCHAR(30) NOT NULL, 
	comment VARCHAR(280), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_match_ratings_once UNIQUE (match_id, rater_id, ratee_id), 
	CONSTRAINT ck_match_ratings_score CHECK (score >= 1 AND score <= 5), 
	CONSTRAINT ck_match_ratings_impression CHECK (impression IN ('fair_play', 'great_partner', 'competitive', 'punctual', 'learning')), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(rater_id) REFERENCES users (id), 
	FOREIGN KEY(ratee_id) REFERENCES users (id)
);

CREATE INDEX ix_match_ratings_match_id ON match_ratings (match_id);

CREATE INDEX ix_match_ratings_ratee_id ON match_ratings (ratee_id);

CREATE INDEX ix_match_ratings_rater_id ON match_ratings (rater_id);

CREATE TABLE notifications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	message VARCHAR(300) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	link VARCHAR(200), 
	related_match_id INTEGER, 
	related_user_id INTEGER, 
	is_read BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(related_match_id) REFERENCES matches (id) ON DELETE SET NULL, 
	FOREIGN KEY(related_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_notifications_user_read ON notifications (user_id, is_read);
