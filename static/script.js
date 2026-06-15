document.addEventListener("DOMContentLoaded", function () {

    const toggleBtn = document.getElementById("menu-toggle");
    const sidebar = document.querySelector(".sidebar");
    const overlay = document.getElementById("overlay");

    if (toggleBtn && sidebar && overlay) {

        toggleBtn.addEventListener("click", function () {

            const isActive = sidebar.classList.contains("active");

            if (isActive) {
                sidebar.classList.remove("active");
                overlay.classList.remove("active");
                document.body.classList.remove("no-scroll");
            } else {
                sidebar.classList.add("active");
                overlay.classList.add("active");
                document.body.classList.add("no-scroll");
            }

        });

        overlay.addEventListener("click", function () {
            sidebar.classList.remove("active");
            overlay.classList.remove("active");
            document.body.classList.remove("no-scroll");
        });

    }

    // ============================
    // STUDENTS FILTER LOGIC
    // ============================

    const classFilter = document.getElementById("classFilter");
    const courseFilter = document.getElementById("courseFilter");
    const searchInput = document.querySelector('input[name="search"]');

    // ✅ AUTO SUBMIT FUNCTION
    function autoSubmit() {
        const form = document.querySelector("form");
        if (form) {
            form.submit();
        }
    }

    if (classFilter && courseFilter) {

        // 🔁 CLASS CHANGE
        classFilter.addEventListener("change", function () {

            const selectedClass = this.value;

            courseFilter.innerHTML = '<option value="">Select Course</option>';

            if (selectedClass === "") {
                courseFilter.style.display = "none";
                autoSubmit(); // ✅ auto filter
                return;
            }

            fetch(`/get_courses?class=${selectedClass}`)
                .then(response => response.json())
                .then(data => {

                    if (data.length === 0) {
                        courseFilter.style.display = "none";
                    } else {
                        courseFilter.style.display = "block";

                        data.forEach(course => {
                            const option = document.createElement("option");
                            option.value = course.id;
                            option.textContent = course.course_name;
                            courseFilter.appendChild(option);
                        });
                    }

                    autoSubmit(); // ✅ auto filter

                })
                .catch(error => console.error("Error:", error));

        });

        // 🔁 COURSE CHANGE
        courseFilter.addEventListener("change", function () {
            autoSubmit(); // ✅ auto filter
        });

        // 🔁 SEARCH TYPE (DELAY)
        if (searchInput) {
            searchInput.addEventListener("input", function () {

                clearTimeout(this.delay);

                this.delay = setTimeout(() => {
                    autoSubmit();
                }, 500);
            });
        }

        // ✅ PAGE LOAD RETAIN
        const selectedClass = classFilter.value;
        const selectedCourseId = courseFilter.getAttribute("data-selected");

        if (selectedClass) {

            fetch(`/get_courses?class=${selectedClass}`)
                .then(res => res.json())
                .then(data => {

                    courseFilter.innerHTML = '<option value="">Select Course</option>';

                    if (data.length > 0) {
                        courseFilter.style.display = "block";
                    }

                    data.forEach(course => {
                        const option = document.createElement("option");

                        option.value = course.id;
                        option.textContent = course.course_name;

                        if (selectedCourseId && selectedCourseId == course.id) {
                            option.selected = true;
                        }

                        courseFilter.appendChild(option);
                    });

                });
        }

    }

});


// ============================
// ADD STUDENT PAGE LOGIC
// ============================

const classDropdown = document.getElementById("classDropdown");
const courseDropdown = document.getElementById("courseDropdown");

if (classDropdown && courseDropdown) {

    classDropdown.addEventListener("change", function () {

        const selectedClass = this.value;

        courseDropdown.innerHTML = '<option value="">-- Select Course --</option>';

        if (selectedClass === "") return;

        fetch(`/get_courses?class=${selectedClass}`)
            .then(res => res.json())
            .then(data => {

                data.forEach(course => {
                    const option = document.createElement("option");

                    option.value = course.id;
                    option.textContent = course.course_name;

                    courseDropdown.appendChild(option);
                });

            })
            .catch(error => console.error("Error:", error));

    });

}

// ============================
// EDIT PAGE AUTO LOAD
// ============================

if (classDropdown && courseDropdown) {

    const selectedClass = classDropdown.value;
    const selectedCourseId = courseDropdown.getAttribute("data-selected");

    if (selectedClass) {

        fetch(`/get_courses?class=${selectedClass}`)
            .then(res => res.json())
            .then(data => {

                data.forEach(course => {
                    const option = document.createElement("option");

                    option.value = course.id;
                    option.textContent = course.course_name;

                    if (selectedCourseId && selectedCourseId == course.id) {
                        option.selected = true;
                    }

                    courseDropdown.appendChild(option);
                });

            });
    }
}