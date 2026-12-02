
import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import axios from "axios";

const API = "/api";

function Booking() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [loggedInUser, setLoggedInUser] = useState(null);
  const [room, setRoom] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState("");

  const [form, setForm] = useState({
    name: "",
    email: "",
    checkIn: "",
    checkOut: "",
    guests: 1
  });

  // FETCH LOGGED-IN USER FROM FLASK SESSION
  useEffect(() => {
    async function fetchUser() {
      try {
        const response = await axios.get(`${API}/auth/me`, {
          withCredentials: true
        });

        if (response.data.role !== "user") {
          navigate("/login");
          return;
        }

        setLoggedInUser(response.data);

        setForm((prev) => ({
          ...prev,
          name: response.data.username,
          email: response.data.email
        }));

      } catch (error) {
        navigate("/login");
      }
    }

    fetchUser();
  }, [navigate]);

  // FETCH SELECTED ROOM
  useEffect(() => {
    async function fetchRoom() {
      try {
        const response = await axios.get(`${API}/admin/rooms`, {
          withCredentials: true
        });

        const selectedRoom = response.data.find(
          (item) => String(item.room_id) === String(id)
        );

        if (selectedRoom) {
          setRoom({
            id: selectedRoom.room_id,
            name: selectedRoom.property_name,
            image: selectedRoom.image_url,
            location: selectedRoom.location,
            type: selectedRoom.property_type,
            description: selectedRoom.description,
            price: Number(selectedRoom.price_per_night)
          });
        } else {
          setMessage("Room not found.");
        }

      } catch (error) {
  console.log("AUTH ERROR:", error.response?.status);
  console.log("AUTH RESPONSE:", error.response?.data);
  console.log("AUTH ERROR DETAILS:", error);

  setMessage("Session verification failed. Please check console.");
}  finally {
        setLoading(false);
      }
    }

    fetchRoom();
  }, [id]);

  // UPDATE FORM
  function handleChange(e) {
    const { name, value } = e.target;

    setForm((prev) => ({
      ...prev,
      [name]: value
    }));
  }

  // CALCULATE TOTAL PRICE
  const nights =
    form.checkIn && form.checkOut
      ? Math.max(
          0,
          Math.round(
            (new Date(`${form.checkOut}T00:00:00`).getTime() -
              new Date(`${form.checkIn}T00:00:00`).getTime()) /
              (1000 * 60 * 60 * 24)
          )
        )
      : 0;

  const totalPrice = room ? nights * room.price : 0;

  // CREATE BOOKING
  async function handleBooking(e) {
    e.preventDefault();
    setMessage("");

    if (!loggedInUser) {
      navigate("/login");
      return;
    }

    if (!room) {
      setMessage("Room details are unavailable.");
      return;
    }

    if (!form.checkIn || !form.checkOut) {
      setMessage("Please select check-in and check-out dates.");
      return;
    }

    if (nights <= 0) {
      setMessage("Check-out date must be after check-in date.");
      return;
    }

    if (
      new Date(`${form.checkIn}T00:00:00`) <
      new Date(new Date().toDateString())
    ) {
      setMessage("Check-in date cannot be in the past.");
      return;
    }

    try {
      setSubmitting(true);

      const response = await axios.post(
        `${API}/user/bookings`,
        {
          room_id: room.id,
          check_in: form.checkIn,
          check_out: form.checkOut,
          guests: Number(form.guests)
        },
        {
          withCredentials: true
        }
      );

      if (response.data.status === "success") {
        alert("Booking created successfully!");
        navigate("/my-bookings");
      }

    } catch (error) {
      console.error("Booking Error:", error);

      setMessage(
        error.response?.data?.message ||
        "Unable to create booking. Please try again."
      );

    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="container my-5 text-center">
        <div className="spinner-border text-primary"></div>
        <p>Loading booking details...</p>
      </div>
    );
  }

  if (!room) {
    return (
      <div className="container my-5">
        <div className="alert alert-danger">
          {message || "Room not found."}
        </div>
      </div>
    );
  }

  return (
    <div className="container my-5">
      <div className="row g-4">

        {/* ROOM DETAILS */}
        <div className="col-md-5">
          <div className="card shadow-sm">
            <img
              src={room.image}
              className="card-img-top"
              alt={room.name}
              style={{ height: "260px", objectFit: "cover" }}
            />

            <div className="card-body">
              <h4>{room.name}</h4>
              <p className="text-secondary">{room.location}</p>
              <p>{room.description}</p>

              <h5 className="text-primary">
                ₹{room.price} / night
              </h5>
            </div>
          </div>
        </div>

        {/* BOOKING FORM */}
        <div className="col-md-7">
          <div className="card shadow-sm">
            <div className="card-body p-4">

              <h2 className="mb-4">Book Your Stay</h2>

              <form onSubmit={handleBooking}>

                <label className="form-label">Customer Name</label>
                <input
                  type="text"
                  className="form-control mb-3"
                  value={form.name}
                  readOnly
                />

                <label className="form-label">Email</label>
                <input
                  type="email"
                  className="form-control mb-3"
                  value={form.email}
                  readOnly
                />

                <label className="form-label">Check-in Date</label>
                <input
                  type="date"
                  name="checkIn"
                  className="form-control mb-3"
                  value={form.checkIn}
                  min={new Date().toISOString().split("T")[0]}
                  onChange={handleChange}
                  required
                />

                <label className="form-label">Check-out Date</label>
                <input
                  type="date"
                  name="checkOut"
                  className="form-control mb-3"
                  value={form.checkOut}
                  min={form.checkIn || new Date().toISOString().split("T")[0]}
                  onChange={handleChange}
                  required
                />

                <label className="form-label">Number of Guests</label>
                <input
                  type="number"
                  name="guests"
                  className="form-control mb-3"
                  min="1"
                  value={form.guests}
                  onChange={handleChange}
                  required
                />

                <div className="bg-light rounded p-3 mb-3">
                  <p className="mb-1">
                    Price per night: ₹{room.price}
                  </p>

                  <p className="mb-1">
                    Total nights: {nights}
                  </p>

                  <h5 className="text-primary mb-0">
                    Total Amount: ₹{totalPrice}
                  </h5>
                </div>

                {message && (
                  <div className="alert alert-danger">
                    {message}
                  </div>
                )}

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={submitting}
                >
                  {submitting ? "Booking..." : "Confirm Booking"}
                </button>

              </form>

            </div>
          </div>
        </div>

      </div>
    </div>
  );
}

export default Booking;
