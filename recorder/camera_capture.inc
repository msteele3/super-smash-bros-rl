// Build fd471eb4, the two paths of sv_camera_manager::world_to_screen.
struct CameraSample {
    unsigned flags, reserved;
    float width, height, view[16], projection[16];
};
static_assert(sizeof(CameraSample) == 144);
CameraSample camera_sample;

const char* render_camera(const void* selector) {
    if (at<void*>(selector, 0xd8))
        return at<const char*>(selector, 0xe0);
    return reinterpret_cast<const char*>(image_base + 0x4340ee0);
}

void read_camera(bool ready) {
    camera_sample = {};
    if (!ready)
        return;
    auto base = reinterpret_cast<const char*>(image_base);
    auto& camera = camera_sample;
    const float width = at<float>(base, 0x6453020), height = at<float>(base, 0x6453024);
    if (width >= 0 && width < 65536 && height >= 0 && height < 65536) {
        camera.width = width ? static_cast<unsigned>(width) : 1920;
        camera.height = height ? static_cast<unsigned>(height) : 1080;
        if (camera.width > 0 && camera.height > 0)
            camera.flags |= 1;
    }
    auto manager = at<void**>(base, 0x4319ab0);
    if (manager && *manager)
        camera.flags |= 4;
    auto root = at<void*>(base, 0x4344568);
    auto v = root ? at<void*>(root, 0x478) : nullptr;
    auto p = at<void*>(base, 0x4343e58);
    if (!v || !p)
        return;
    auto view = render_camera(v), proj = render_camera(p);
    if (!view || !proj)
        return;
    for (unsigned i = 0; i < 16; ++i) {
        camera.view[i] = at<float>(view, i * 4);
        camera.projection[i] = at<float>(proj, 0x280 + i * 4);
        if (!__builtin_isfinite(camera.view[i]) || !__builtin_isfinite(camera.projection[i]))
            return;
    }
    camera.flags |= 2;
}

void read_screen_point(Object& o) {
    if (!__builtin_isfinite(o.pos.x) || !__builtin_isfinite(o.pos.y) || !__builtin_isfinite(o.pos.z))
        return;
    const Simd4 point{o.pos.x, o.pos.y, o.pos.z, 0};
    if (camera_sample.flags & 2) {
        const auto xy = screen_point(point, false);
        if (__builtin_isfinite(xy[0]) && __builtin_isfinite(xy[1])) {
            o.render_xy = {xy[0], xy[1]};
            o.screen_flags |= 16;
        }
    }
    if (camera_sample.flags & 4) {
        const auto xy = screen_point(point, true);
        if (__builtin_isfinite(xy[0]) && __builtin_isfinite(xy[1])) {
            o.gameplay_xy = {xy[0], xy[1]};
            o.screen_flags |= 32;
        }
    }
}
