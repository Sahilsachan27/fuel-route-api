# Smart Fuel Route Planner 🚚⛽

Hey there! Welcome to my Fuel Route Planner API. 

## What is this?
Basically, if you're driving a long distance (say, a truck from Chicago to Dallas), you want to spend as little money on gas as possible. Since fuel prices fluctuate wildly between different states and cities, planning your stops can save a lot of cash.

This API takes your starting point and destination, figures out the driving route using OpenRouteService, and calculates exactly **when** and **where** you should stop for fuel to minimize the total cost. It assumes the vehicle gets 10 miles to the gallon and has a 500-mile tank range.

## How it works under the hood
I wanted this API to be extremely fast and efficient, so I avoided pinging external APIs thousands of times or doing heavy geocoding for every single gas station on the fly. 

Here is the approach I took:
1. **One API Call:** It calls OpenRouteService exactly *once* to get the entire route polyline and total distance.
2. **State-Level Spatial Lookups:** The provided dataset of 8,000+ stations is loaded using pandas and grouped by state. As the algorithm travels along the route, it resolves the state boundaries and picks the cheapest station available before the tank runs dry. 
3. **Greedy Look-Ahead Algorithm:** It doesn't just stop whenever the tank gets low. It looks ahead along your route to see if there is an even cheaper station it can reach before hitting empty, ensuring the math is perfectly optimized.

## How to run it locally

1. **Setup your environment:**
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Add your API Key:**
   Copy the `.env.example` file to `.env` and drop in your free OpenRouteService API key.

3. **Start the server:**
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```

4. **Test it out:**
   Send a `POST` request to `http://127.0.0.1:8000/api/plan/` via Postman with the following JSON body:
   ```json
   {
       "start": "Chicago, IL",
       "finish": "Dallas, TX"
   }
   ```

## Tech Stack
- **Django 5 & Django REST Framework:** For a clean, modular backend structure.
- **Pandas:** To load and query the CSV data super fast.
- **GeoPy:** For translating city strings into latitude/longitude coordinates.
- **OpenRouteService:** For the core routing engine.

Feel free to poke around the `route_planner/utils/optimizer.py` file to see the core routing logic. That's where the real magic happens. Let me know if you have any questions!
